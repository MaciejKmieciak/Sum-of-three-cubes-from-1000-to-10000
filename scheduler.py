"""Bounded out-of-order scheduling helpers; persisted cursors remain schema 3."""
from collections import defaultdict, deque
from bisect import bisect_left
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


class StageDispatcher:
    """Independent per-target/strip cursors with bounded replay exposure.

    Issuing work never changes the checkpoint. A slow target cannot stop
    dispatch to other targets. The ledger, not the dispatcher, commits work.
    """
    def __init__(self, state, unresolved, ranges, controller, batch_size, small_primes):
        self.state = state
        self.unresolved = unresolved
        self.ranges = ranges
        self.controller = controller
        self.batch_size = batch_size
        self.small_primes = small_primes
        self.next = {(n, phase): bounds[0] for phase, rs in ranges.items()
                     for n, bounds in rs.items()}
        self.issued = defaultdict(deque)
        self.per_target_limit = 32
        self.exhausted = False

    def take(self):
        any_unsent = False
        for phase in ('a', 'b'):
            eligible = []
            for n, bounds in self.ranges[phase].items():
                key = (n, phase)
                left = self.next[key]
                if n not in self.unresolved or left > bounds[1]:
                    continue
                any_unsent = True
                pending = self.issued[key]
                cursor = self.state['numbers'][str(n)].get('p' + phase, 0)
                while pending and pending[0] <= cursor:
                    pending.popleft()
                if len(pending) < self.per_target_limit:
                    eligible.append((left, n, bounds))
            if not eligible:
                continue
            left, n, bounds = min(eligible)
            _, end, dl, dh, zmin, zmax = bounds
            right = min(end, left + self.controller.width(phase, left) - 1)
            # Include the next prime rather than scheduling an empty narrow
            # integer interval. The special modulus-one class stays intact.
            if left > 1 and right < 1_000_000:
                i = bisect_left(self.small_primes, left)
                if i < len(self.small_primes):
                    right = min(end, max(right, int(self.small_primes[i])))
            limit = 1 if left < 1_000_000 else self.batch_size
            ns = sorted(k for start, k, b in eligible
                        if start == left and b[1:] == bounds[1:])[:limit]
            for k in ns:
                key = (k, phase)
                self.next[key] = right + 1
                self.issued[key].append(right)
            return tuple((k, phase, left, right, dl, dh, zmin, zmax) for k in ns)
        self.exhausted = not any_unsent
        return None


class TaskWindow:
    """Bound the executor queue independently of checkpoint order."""
    def __init__(self, workers):
        self.queue_limit = 4 * workers
        self.submitted = 0
        self.retired = 0
        self.outstanding = set()
        self.recent = deque(maxlen=256)
        self.completed = 0

    def can_submit(self, pending):
        return pending < self.queue_limit

    def issue(self):
        seq = self.submitted
        self.submitted += 1
        self.outstanding.add(seq)
        return seq

    def complete(self, seq, elapsed, nonempty=True):
        if seq not in self.outstanding:
            raise RuntimeError('Invalid task sequence completion')
        self.outstanding.remove(seq)
        if nonempty:
            self.recent.append(elapsed)
        self.completed += 1
        self.retired += 1
