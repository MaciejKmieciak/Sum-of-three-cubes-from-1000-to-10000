"""Spawn, persistent results, real two-stage resume and engine-switch regression."""
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT=Path(__file__).with_name('main_bs_auto_hybrid.py')
FILES=('solutions.csv','progress_bs_auto.json','unresolved.txt')


class IntegrationTests(unittest.TestCase):
    def test_two_stage_and_switch(self):
        def run(folder,engine,stages,extra=()):
            subprocess.run([sys.executable,str(SCRIPT),'--engine',engine,'--directory',str(folder),
                            '--n-min','1001','--n-max','1150','--d-max','150','--z-max','1500',
                            '--workers','2','--block','37','--stages',str(stages),'--checkpoint-blocks','100',*extra],
                           check=True,capture_output=True,text=True)
        with tempfile.TemporaryDirectory(prefix='cubes_real_integration_') as root:
            root=Path(root); old=root/'old'; new=root/'new'; mixed=root/'mixed'
            run(old,'previous',1)
            shutil.copytree(old,mixed)
            run(old,'previous',1)
            run(new,'optimized',2)
            run(mixed,'optimized',1)
            for f in FILES:
                self.assertEqual((old/f).read_bytes(),(new/f).read_bytes(),f)
                self.assertEqual((old/f).read_bytes(),(mixed/f).read_bytes(),f)
            final=json.loads((new/'progress_bs_auto.json').read_text())
            self.assertEqual(final['last'],[300,3000]); self.assertIsNone(final['target'])
            with (new/'solutions.csv').open() as f:
                rows=list(csv.DictReader(f))
            self.assertTrue(rows)
            for row in rows:
                self.assertEqual(sum(int(row[k])**3 for k in ('x','y','z')),int(row['n']))
            print(f'Integration: {len(rows)} exact representations; identical files',flush=True)

if __name__=='__main__': unittest.main()
