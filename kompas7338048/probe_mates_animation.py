from __future__ import annotations
import inspect, pathlib, re
import ksapi
import constants3d

terms=("mate","constraint","dependent","relation","motion","animation","animat")
print("KSAPI_MATCHES")
for name,obj in sorted(vars(ksapi).items()):
    low=name.lower()
    if any(t in low for t in terms):
        print(name, type(obj).__name__)
print("CONSTANTS3D_MATCHES")
for name,val in sorted(vars(constants3d.constants).items()):
    low=name.lower()
    if any(t in low for t in terms):
        print(name, val)
p=pathlib.Path(ksapi.__file__)
print("KSAPI_FILE",p)
try:
    txt=p.read_text(encoding="utf-8",errors="ignore")
    for pat in ["Mate","Constraint","Dependent","Relation","Motion","Animation"]:
        hits=sorted(set(re.findall(r"\b\w*"+pat+r"\w*\b",txt,re.I)))
        print(pat, hits[:100])
except Exception as e:
    print("READ_ERROR",repr(e))
root=pathlib.Path("/opt/ascon")
matches=[]
for q in root.rglob("*"):
    try:
        if q.is_file() and ("animat" in q.name.lower() or q.suffix.lower()==".rtw"):
            matches.append(str(q))
    except Exception:
        pass
print("ANIMATION_FILES",matches[:200])
print("RESULT=7338048_MATES_ANIMATION_PROBE_PASS")
