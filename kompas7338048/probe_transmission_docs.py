from __future__ import annotations
import pathlib, re, inspect
import ksapi
from constants3d import constants as c3d

TOKENS = [
    "IMate3DTransmission_SetScale",
    "IMate3DTransmission_SetMotionType1",
    "IMate3DTransmission_SetTrajectory1",
    "IComponentPositioner_Prepare",
    "IComponentPositioner_RotateComponent",
    "ksMMotionLinear",
    "ksMMotionRotation",
]
roots=[pathlib.Path("/opt/ascon/kompas3d-v25"), pathlib.Path("/opt/ascon")]
seen=set()
for root in roots:
    if not root.exists(): continue
    for p in root.rglob("*"):
        try:
            if not p.is_file() or p in seen or p.stat().st_size > 12_000_000:
                continue
            seen.add(p)
            if p.suffix.lower() not in {".h",".hpp",".hh",".txt",".py",".html",".htm",".xml",".md"}:
                continue
            txt=p.read_text(encoding="utf-8",errors="ignore")
            matched=[t for t in TOKENS if t.lower() in txt.lower()]
            if not matched:
                continue
            print("FILE",p,flush=True)
            for t in matched:
                low=txt.lower(); pos=low.find(t.lower())
                print("TOKEN",t,"POS",pos,flush=True)
                if pos>=0:
                    print(txt[max(0,pos-2500):pos+4500],flush=True)
        except Exception:
            pass

print("POSITIONER_CONSTANTS",flush=True)
for name in sorted(dir(c3d)):
    low=name.lower()
    if any(t in low for t in ("position","drag","move","rotate","component")):
        try: print(name,getattr(c3d,name),flush=True)
        except Exception: pass

for clsname in ("IComponentPositioner","IMate3DTransmission"):
    cls=getattr(ksapi,clsname,None)
    print("CLASS",clsname,cls,flush=True)
    if cls:
        try: print(inspect.getsource(cls)[:40000],flush=True)
        except Exception as e: print("SOURCE_ERR",repr(e),flush=True)

print("RESULT=7338048_TRANSMISSION_DOCS_PROBE_PASS",flush=True)
