"""Create a consistent snapshot, inspect progress, migrate V13 or restore to a fresh directory."""
import argparse,io
from campaign import *
from state import lock
from events import totals
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('action',choices=['backup','restore','status','import','export'])
p.add_argument('--zip',type=Path,default=ROOT/'latest.zip')
p.add_argument('--data',type=Path,default=DEFAULT)
a=p.parse_args()
folder=a.data
if a.action in ('restore','import'):
    with zipfile.ZipFile(a.zip) as z:
        raw=z.read('data/state.v4')
        if a.action=='import':
            require('data/'+FILE not in z.namelist(),'Use restore for V14')
            s=seed(raw)
        else:
            s=parse(z.read('data/'+FILE))
            require(s['base']==hashlib.sha256(raw).hexdigest(),'Base mismatch')
    folder.mkdir(parents=True,exist_ok=True)
    with lock(folder):
        require(not (folder/FILE).exists() and not (folder/'state.v4').exists(),'Choose a new --data directory')
        atomic(folder/'state.v4',raw);save(folder,s);export(folder,s)
elif a.action=='backup':
    require(a.zip.suffix=='.zip','Expected .zip')
    s=read(folder)
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('data/'+FILE,encode(s))
        z.write(folder/'state.v4','data/state.v4')
    atomic(a.zip.resolve(),buf.getvalue())
    print(a.zip.resolve())
elif a.action=='export':
    with lock(folder):
        s=read(folder);export(folder,s)
else:s=read(folder)
print('Remaining targets by mode:',counts(s),'| segments:',s['blocks'],'| representations:',totals(s))
