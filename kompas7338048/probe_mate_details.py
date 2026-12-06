from __future__ import annotations
import inspect, pathlib, re
import ksapi
from constants3d import constants as c3d

print("MATE_CONSTANTS")
for n in sorted(dir(c3d)):
    if n.startswith("mc_") or "Mate" in n or "mate" in n.lower() or "Motion" in n:
        try: print(n, getattr(c3d,n))
        except Exception: pass

for clsname in ["IMateConstraints3D","IMateConstraint3D","IMate3DTransmission","IKompasDocument3D"]:
    cls=getattr(ksapi,clsname,None)
    print("CLASS",clsname,cls)
    if cls is not None:
        names=[n for n in dir(cls) if not n.startswith("_")]
        print("METHODS",names)
        try:
            print("SOURCE",inspect.getsource(cls)[:20000])
        except Exception as e:
            print("SOURCE_ERROR",repr(e))

txt=pathlib.Path(ksapi.__file__).read_text(encoding="utf-8",errors="ignore")
for token in ["IMateConstraints3D_Add","IMateConstraint3D_SetBaseObject1","IMateConstraint3D_SetBaseObject2","IMate3DTransmission_SetScale","IKompasDocument3D_GetMateConstraints"]:
    i=txt.find(token)
    print("TOKEN",token,"INDEX",i)
    if i>=0: print(txt[max(0,i-1800):i+5000])

print("RESULT=7338048_MATE_DETAILS_PASS")
