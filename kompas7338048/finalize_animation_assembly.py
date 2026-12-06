from __future__ import annotations
import hashlib, pathlib, time, zipfile
import ksapi
from constants import constants as c
from constants3d import constants as c3d

ROOT=pathlib.Path("animation7338048").resolve()
SRC=ROOT/"7338048_Механизм_Сборка_ANIMATION.a3d"
FINAL=ROOT/"7338048_Механизм_Сборка.a3d"

def req(v,msg):
    if v is None or (isinstance(v,bool) and not v):
        raise RuntimeError(msg)
    return v
def native_gate(p):
    req(p.is_file() and p.stat().st_size>1024,"final A3D missing/small")
    req(zipfile.is_zipfile(p),"final A3D not native container")
    with zipfile.ZipFile(p) as z:
        req(z.testzip() is None,"final A3D CRC")
        names=set(z.namelist()); req("Contents" in names and "FileInfo" in names,"final A3D core members")

app=None
for _ in range(60):
    app=ksapi.GetKompas()
    if app is not None: break
    time.sleep(1)
req(app,"KOMPAS API")
docs=req(app.GetDocuments(),"Documents")
doc=req(docs.Open(str(SRC),True,False),"open source mated A3D")
d3=req(ksapi.IKompasDocument3D(doc),"I3D")
top=req(d3.GetTopPart(),"top")
req(top.RebuildModel(True),"source rebuild")
req(top.GetParts().GetCount()==10,"source component count")
mates=d3.GetMateConstraints()
req(mates.GetCount()==12,f"source mate count {mates.GetCount()}")
for i in range(mates.GetCount()):
    req(mates.GetMateConstraint3D(i).IsValid(),f"source mate {i} invalid")
if FINAL.exists(): FINAL.unlink()
req(doc.SaveAs(str(FINAL)),"KOMPAS SaveAs final A3D")
native_gate(FINAL)
doc.Close(c.kdDoNotSaveChanges)

rd=req(docs.Open(str(FINAL),True,False),"reopen final A3D")
rd3=req(ksapi.IKompasDocument3D(rd),"final I3D")
rtop=req(rd3.GetTopPart(),"final top")
req(rtop.RebuildModel(True),"final rebuild")
req(rtop.GetParts().GetCount()==10,"final component count")
rm=rd3.GetMateConstraints()
req(rm.GetCount()==12,f"final mate count {rm.GetCount()}")
counts={}
for i in range(rm.GetCount()):
    q=req(rm.GetMateConstraint3D(i),f"final mate {i}")
    req(q.IsValid(),f"final mate {i} invalid")
    t=int(q.GetConstraintType()); counts[t]=counts.get(t,0)+1
req(counts.get(c3d.mc_Transmission,0)==3,f"transmissions {counts}")
req(counts.get(c3d.mc_Dependent,0)==3,f"dependent {counts}")
req(counts.get(c3d.mc_Coincidence,0)==2,f"coincidence {counts}")
req(counts.get(c3d.mc_Concentric,0)==2,f"concentric {counts}")\nreq(counts.get(c3d.mc_Parallel,0)==1,f"parallel {counts}")\nreq(counts.get(c3d.mc_Distance,0)==1,f"distance {counts}")
rd.Close(c.kdDoNotSaveChanges)
print("FINAL_A3D",FINAL.name,FINAL.stat().st_size,hashlib.sha256(FINAL.read_bytes()).hexdigest(),flush=True)
print("FINAL_MATE_COUNTS",counts,flush=True)
print("RESULT=7338048_FINAL_NATIVE_MATED_A3D_PASS",flush=True)
