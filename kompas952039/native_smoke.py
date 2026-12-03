from __future__ import annotations
import pathlib, time, zipfile, hashlib
import ksapi
from constants import constants as c
from constants3d import constants as c3d

ROOT = pathlib.Path("native952039_smoke").resolve()
ROOT.mkdir(exist_ok=True)

def req(v, msg):
    if v is None or (isinstance(v, bool) and not v):
        raise RuntimeError(msg)
    return v

app = None
for _ in range(60):
    app = ksapi.GetKompas()
    if app is not None:
        break
    time.sleep(1)
req(app, "KOMPAS API not ready")
print("APP", app.GetApplicationName(True))
print("BUILD", app.GetBuildNumber())

docs = req(app.GetDocuments(), "Documents")

# Native M3D
part_doc = req(docs.AddWithDefaultSettings(c.ksDocumentPart, True), "new part")
d3 = req(ksapi.IKompasDocument3D(part_doc), "I3D")
part = req(d3.GetTopPart(), "top part")
part.SetName("952039 smoke part")
model = req(part.GetModelContainer(), "model container")

sk = req(model.GetSketchs().Add(), "sketch")
sk.SetPlane(req(part.GetDefaultObject(c3d.o3d_planeXOY), "XOY"))
req(sk.Update(), "sketch update")
frag = req(sk.BeginEdit(False), "begin edit")
view = req(frag.GetViewsAndLayersManager().GetViews().GetActiveView(), "view")
dc = req(ksapi.IDrawingContainer(view), "drawing container")
ci = req(dc.GetCircles().Add(), "circle")
ci.SetXc(0.0); ci.SetYc(0.0); ci.SetRadius(25.0); ci.SetStyle(c.ksCSNormal)
req(ci.Update(), "circle update")
req(sk.EndEdit(), "end edit")

ex = req(model.GetExtrusions().Add(c3d.o3d_bossExtrusion), "extrusion")
ex.SetProfiles([sk])
ex.SetDirection(c3d.dtNormal)
req(ex.SetSideParameters(True, c3d.etBlind, 40.0, 0.0, False, None), "extrusion depth")
req(ex.Update(), "extrusion update")
req(part.RebuildModel(True), "rebuild part")

m3d = ROOT / "952039_smoke_part.m3d"
req(part_doc.SaveAs(str(m3d)), "save m3d")
req(m3d.is_file() and m3d.stat().st_size > 1024, "m3d missing")
req(zipfile.is_zipfile(m3d), "m3d not KOMPAS container")
part_doc.Close(c.kdDoNotSaveChanges)

# Native A3D
assy_doc = req(docs.AddWithDefaultSettings(c.ksDocumentAssembly, True), "new assembly")
assy3 = req(ksapi.IKompasDocument3D(assy_doc), "assy I3D")
top = req(assy3.GetTopPart(), "assy top")
top.SetName("952039 smoke assembly")
parts = req(top.GetParts(), "parts")
component = req(parts.AddFromFile(str(m3d), True, True), "insert part")
component.SetName("Smoke Part")
component.SetFixed(True)
req(top.RebuildModel(True), "rebuild assembly")
a3d = ROOT / "952039_smoke_assembly.a3d"
req(assy_doc.SaveAs(str(a3d)), "save a3d")
req(a3d.is_file() and a3d.stat().st_size > 1024, "a3d missing")
req(zipfile.is_zipfile(a3d), "a3d not KOMPAS container")
assy_doc.Close(c.kdDoNotSaveChanges)

# Reopen both
for p, dtype in [(m3d, c.ksDocumentPart), (a3d, c.ksDocumentAssembly)]:
    d = req(docs.Open(str(p), True, False), f"reopen {p.name}")
    req(d.GetDocumentType() == dtype, f"wrong type {p.name}")
    d3r = req(ksapi.IKompasDocument3D(d), "reopen I3D")
    tr = req(d3r.GetTopPart(), "reopen top")
    req(tr.RebuildModel(True), "reopen rebuild")
    print("REOPEN_OK", p.name, d.GetDocumentType(), p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest())
    d.Close(c.kdDoNotSaveChanges)

print("RESULT=NATIVE_M3D_A3D_SMOKE_PASS")

# trigger native smoke after workflow validation
