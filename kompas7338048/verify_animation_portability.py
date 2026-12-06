from __future__ import annotations
import pathlib, shutil, time
import ksapi
from constants import constants as c
from constants3d import constants as c3d

SRC=pathlib.Path("animation7338048").resolve()
BASE=pathlib.Path("native7338048").resolve()
PORT=pathlib.Path("portable7338048_animation").resolve()
HIDDEN_SRC=pathlib.Path("animation7338048_hidden").resolve()
HIDDEN_BASE=pathlib.Path("native7338048_hidden").resolve()

def req(v,msg):
    if v is None or (isinstance(v,bool) and not v):
        raise RuntimeError(msg)
    return v

app=None
for _ in range(60):
    app=ksapi.GetKompas()
    if app is not None: break
    time.sleep(1)
req(app,"KOMPAS API")
docs=req(app.GetDocuments(),"Documents")

if PORT.exists(): shutil.rmtree(PORT)
if HIDDEN_SRC.exists(): shutil.rmtree(HIDDEN_SRC)
if HIDDEN_BASE.exists(): shutil.rmtree(HIDDEN_BASE)
shutil.copytree(SRC,PORT)

# Hide both original component search locations. A portable assembly must resolve
# against the copied folder only.
SRC.rename(HIDDEN_SRC)
if BASE.exists():
    BASE.rename(HIDDEN_BASE)
try:
    a3d=PORT/"7338048_Механизм_Сборка.a3d"
    doc=req(docs.Open(str(a3d),True,False),"open portable animation A3D")
    req(doc.GetDocumentType()==c.ksDocumentAssembly,"portable wrong document type")
    d3=req(ksapi.IKompasDocument3D(doc),"portable I3D")
    top=req(d3.GetTopPart(),"portable top")
    req(top.RebuildModel(True),"portable rebuild")
    parts=top.GetParts()
    req(parts.GetCount()==10,f"portable components {parts.GetCount()}")
    mates=d3.GetMateConstraints()
    req(mates.GetCount()==12,f"portable mates {mates.GetCount()} != 12")
    counts={}
    for i in range(mates.GetCount()):
        q=req(mates.GetMateConstraint3D(i),f"mate {i}")
        req(q.IsValid(),f"portable mate {i} invalid")
        t=int(q.GetConstraintType())
        counts[t]=counts.get(t,0)+1
    req(counts.get(c3d.mc_Transmission,0)==3,f"portable transmissions {counts}")
    req(counts.get(c3d.mc_Dependent,0)==3,f"portable dependent {counts}")
    req(counts.get(c3d.mc_Coincidence,0)==2,f"portable coincidence {counts}")
    req(counts.get(c3d.mc_Concentric,0)==2,f"portable concentric {counts}")\n    req(counts.get(c3d.mc_Parallel,0)==1,f"portable parallel {counts}")\n    req(counts.get(c3d.mc_Distance,0)==1,f"portable distance {counts}")
    print("PORTABLE_COMPONENTS",parts.GetCount(),flush=True)
    print("PORTABLE_MATE_COUNTS",counts,flush=True)
    doc.Close(c.kdDoNotSaveChanges)
finally:
    if HIDDEN_BASE.exists(): HIDDEN_BASE.rename(BASE)
    if HIDDEN_SRC.exists(): HIDDEN_SRC.rename(SRC)
    shutil.rmtree(PORT,ignore_errors=True)

print("RESULT=7338048_ANIMATION_PORTABILITY_PASS",flush=True)
