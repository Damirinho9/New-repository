from __future__ import annotations
import pathlib, time
import ksapi
from constants import constants as c

A3D=pathlib.Path("animation7338048/7338048_Механизм_Сборка_ANIMATION.a3d").resolve()
OUT=pathlib.Path("video7338048_probe").resolve()
OUT.mkdir(exist_ok=True)

def req(v,msg):
    if v is None or (isinstance(v,bool) and not v):
        raise RuntimeError(msg)
    return v

app=None
for _ in range(60):
    try: app=ksapi.GetKompas()
    except Exception: app=None
    if app is not None: break
    time.sleep(1)
req(app,"KOMPAS API")
doc=req(app.GetDocuments().Open(str(A3D),True,False),"open A3D")
print("DOC",type(doc),[x for x in dir(doc) if not x.startswith("_")],flush=True)
try:
    d1=ksapi.IKompasDocument1(doc)
    print("DOC1",type(d1),[x for x in dir(d1) if not x.startswith("_")],flush=True)
except Exception as e:
    d1=None
    print("DOC1_ERR",repr(e),flush=True)

param=None
errors=[]
for owner in [doc,d1]:
    if owner is None: continue
    if hasattr(owner,"GetInterface"):
        try:
            raw=owner.GetInterface(c.ksObjectRasterConvertParameters)
            print("GET_INTERFACE",owner,raw,type(raw),flush=True)
            if raw is not None:
                try: param=ksapi.IRasterConvertParameters(raw)
                except Exception:
                    param=raw
                break
        except Exception as e: errors.append(("GetInterface",repr(e)))
if param is None:
    raise RuntimeError(f"raster parameters unavailable: {errors}")
print("PARAM",type(param),[x for x in dir(param) if not x.startswith("_")],flush=True)

for call,args in [
    ("Clear",()),
    ("SetRasterFormat",(0,)),
    ("SetColorBPP",(24,)),
    ("SetGreyScale",(False,)),
    ("SetResolution",(96,)),
    ("SetScale",(1.0,)),
    ("SetSaveWorkArea",(True,)),
    ("SetUncompressed",(True,)),
]:
    if hasattr(param,call):
        try:
            r=getattr(param,call)(*args)
            print("PARAM_CALL",call,args,r,flush=True)
        except Exception as e:
            print("PARAM_ERR",call,args,repr(e),flush=True)

frame=OUT/"frame000.bmp"
ok=None
for owner in [doc,d1]:
    if owner is None or not hasattr(owner,"SaveAsToRasterFormat"): continue
    try:
        ok=owner.SaveAsToRasterFormat(str(frame),param)
        print("SAVE_RASTER",type(owner),ok,flush=True)
        if ok: break
    except Exception as e:
        print("SAVE_RASTER_ERR",type(owner),repr(e),flush=True)

req(ok,"SaveAsToRasterFormat failed")
req(frame.exists() and frame.stat().st_size>1000,f"frame missing/small {frame}")
head=frame.read_bytes()[:2]
req(head==b"BM",f"not BMP: {head!r}")
print("FRAME",frame,frame.stat().st_size,flush=True)
doc.Close(c.kdDoNotSaveChanges)
print("RESULT=7338048_KOMPAS_RASTER_FRAME_PASS",flush=True)
