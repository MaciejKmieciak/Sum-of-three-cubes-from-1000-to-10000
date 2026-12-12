"""Bounded out-of-order scheduling helpers; persisted cursors remain schema 3."""
from collections import defaultdict, deque
from statistics import median


class AdaptiveBlocks:
    """Tune integer prime-interval width using actual worker wall durations.

    A separate controller per strip avoids transferring dense-work timings to
    a new-D strip. The cap is user-controlled; stale samples are ignored.
    """
    def __init__(self, maximum, target_seconds, workers):
        self.maximum = maximum
        self.target = target_seconds
        self.window = max(4, min(32, workers))
        self.widths = {}
        self.samples = defaultdict(list)

    def width(self, phase, first):
        if phase not in self.widths:
            # Conservative near the expensive small-prime classes; avoid
            # thousands of tiny tasks on a resume far into a strip.
            self.widths[phase] = min(self.maximum, max(16, min(8192, first // 1024)))
        return self.widths[phase]

    def observe(self, phase, width, elapsed):
        current = self.widths[phase]
        if width < max(1, current // 2) or width > current * 2:
            return
        self.samples[phase].append(max(elapsed, 1e-6) / width)
        if len(self.samples[phase]) < self.window:
            return
        predicted = current * median(self.samples[phase])
        self.samples[phase].clear()
        if 0.6 * self.target <= predicted <= 1.6 * self.target:
            return
        desired = int(self.target / max(predicted, 1e-9) * current)
        self.widths[phase] = min(self.maximum, max(1, current // 2, min(current * 4, desired)))


class CompletionLedger:
    """Only a contiguous chain of finished intervals may advance a cursor."""
    def __init__(self):
        self.gaps = defaultdict(dict)

    def commit(self, record, n, phase, left, right):
        cursor = 'p' + phase
        previous = record.get(cursor, 0)
        key = (n, phase)
        gaps = self.gaps[key]
        if left <= previous or right < left or left in gaps:
            raise RuntimeError(f'Invalid or duplicate completion: {n}, {phase}, {left}-{right}')
        if left != previous + 1:
            gaps[left] = right
            return
        record[cursor] = right
        while record[cursor] + 1 in gaps:
            start = record[cursor] + 1
            record[cursor] = gaps.pop(start)
        if not gaps:
            self.gaps.pop(key, None)

    def retire_solved(self, unresolved):
        for key in list(self.gaps):
            if key[0] not in unresolved:
                del self.gaps[key]

    def __len__(self):
        return sum(map(len, self.gaps.values()))


class TaskWindow:
    """Limit uncommitted lookahead even if one task is indefinitely slow.

    Global sequence retirement only controls memory/replay exposure; actual
    checkpoint commits are independently ordered by target and strip.
    """
    def __init__(self, workers):
        self.queue_limit = 4 * workers
        self.lookahead = 32 * workers
        self.submitted = 0
        self.retired = 0
        self.finished = set()
        self.recent = deque(maxlen=256)
        self.completed = 0

    def can_submit(self, pending):
        return pending < self.queue_limit and self.submitted - self.retired < self.lookahead

    def issue(self):
        seq = self.submitted
        self.submitted += 1
        return seq

    def complete(self, seq, elapsed):
        if not self.retired <= seq < self.submitted or seq in self.finished:
            raise RuntimeError('Invalid task sequence completion')
        self.finished.add(seq)
        self.recent.append(elapsed)
        self.completed += 1
        while self.retired in self.finished:
            self.finished.remove(self.retired)
            self.retired += 1
