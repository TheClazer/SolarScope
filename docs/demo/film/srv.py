import sys,threading
sys.path.insert(0,'../../..')
from solarscope.server import start
_,u=start(8791); open('url.txt','w').write(u); print('up',flush=True); threading.Event().wait()
