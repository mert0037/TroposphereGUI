"""Start or stop the local application without leaving a console open."""
import subprocess,sys,time,urllib.request,json,webbrowser
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
URL='http://127.0.0.1:8765'
(ROOT/'runtime').mkdir(exist_ok=True)
def ready():
    try:
        with urllib.request.urlopen(URL+'/api/state',timeout=1) as response:
            return 'parameters' in json.load(response)
    except Exception: return False
if '--stop' in sys.argv:
    request=urllib.request.Request(URL+'/api/shutdown',data=b'{}',headers={'Content-Type':'application/json','X-ART-Client':'local'})
    try: urllib.request.urlopen(request,timeout=5).read();print('Local ART server stopped.')
    except Exception as e: print('Unable to stop server:',e)
else:
    if not ready():
        log=open(ROOT/'runtime/server.log','a',encoding='utf-8')
        subprocess.Popen([sys.executable,str(ROOT/'app/server.py')],cwd=ROOT,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
        for _ in range(30):
            if ready():break
            time.sleep(.5)
    if ready():webbrowser.open(URL)
    else:
        print('The local server did not start. See runtime/server.log.');input('Press Enter to close.')
