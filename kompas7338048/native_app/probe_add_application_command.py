from __future__ import annotations
import inspect, time
import ksapi
from constants import constants as c

app=None
for _ in range(60):
    try: app=ksapi.GetKompas()
    except Exception: app=None
    if app is not None: break
    time.sleep(1)
if app is None: raise RuntimeError("KOMPAS API unavailable")

terms=("app","application","config","library","lib","прил","конфиг")
for name in sorted(dir(c)):
    low=name.lower()
    if any(t in low for t in terms):
        try:
            v=getattr(c,name)
            if isinstance(v,(int,str,bool,float)):
                print("CONST",name,repr(v),flush=True)
        except Exception:
            pass

for objname,obj in [
    ("IApplication",app),
    ("ApplicationDialogs",app.GetApplicationDialogs()),
    ("ApplicationDialogsUtils",app.GetApplicationDialogsUtils()),
    ("LibraryManager",app.GetLibraryManager()),
]:
    print("OBJECT",objname,type(obj),flush=True)
    print("METHODS",objname,[n for n in dir(obj) if not n.startswith("_")],flush=True)
    try:
        print("SOURCE",objname,inspect.getsource(type(obj))[:30000],flush=True)
    except Exception as e:
        print("SOURCE_ERR",objname,repr(e),flush=True)

print("RESULT=7338048_ADD_APPLICATION_COMMAND_PROBE_PASS",flush=True)
