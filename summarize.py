import sys
from pathlib import Path
import csv,statistics as st
for path in sorted(Path(sys.argv[1] if len(sys.argv)>1 else 'measurements').glob('*.csv')):
 rows=list(csv.DictReader(path.open()))
 for eng in ('Pair243','Fast9847'):
  for part in ('D','Z','both'):
   r=[a for a in rows if a['engine']==eng and (part=='both' or a['box']==part)]
   if not r:continue
   x,y=[sum(float(a[k]) for a in r) for k in ('V12_s','new_s')]
   vals=[float(a['speedup']) for a in r]
   print(path.stem,eng,part,len(r),*[round(v,5) for v in (x,y,x/y,100*(1-y/x),min(vals),st.median(vals),max(vals))])
