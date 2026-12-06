from __future__ import annotations
import hashlib
import json
from pathlib import Path
import time

import ksapi
from constants import constants as c
from constants3d import constants as c3d
import native_lib as lib

ROOT = Path("native7338048_smoke").resolve()
ROOT.mkdir(parents=True, exist_ok=True)

def req(v, msg):
    return lib.req(v, msg)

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

# 1) Native M3D
part_doc, part, model = lib.new_part(app, "7338048 native smoke part")
with lib.sketch(model, part.GetDefaultObject(c3d.o3d_planeXOY)) as (sk, dc):
    lib.circle(dc, 0, 0, 25.0, c.ksCSNormal)
lib.extrude(model, sk, 40.0, name="Smoke extrusion")
lib.check_part(part_doc, "7338048_smoke_part")
m3d = lib.save(part_doc, ROOT / "7338048_smoke_part.m3d")
lib.close(part_doc)

# 2) Native A3D
assy_doc = req(docs.AddWithDefaultSettings(c.ksDocumentAssembly, True), "new assembly")
assy3 = req(ksapi.IKompasDocument3D(assy_doc), "assy I3D")
top = req(assy3.GetTopPart(), "assy top")
top.SetName("7338048 native smoke assembly")
parts = req(top.GetParts(), "parts")
component = req(parts.AddFromFile(str(m3d.resolve()), True, True), "insert part")
component.SetName("7338048 Smoke Part")
component.SetFixed(True)
req(top.RebuildModel(True), "assembly rebuild")
req(parts.GetCount() == 1, "assembly component count")
a3d = lib.save(assy_doc, ROOT / "7338048_smoke_assembly.a3d")
lib.close(assy_doc)

# 3) Native CDW
draw_doc = req(docs.AddWithDefaultSettings(c.ksDocumentDrawing, True), "new drawing")
d2 = req(ksapi.IKompasDocument2D(draw_doc), "drawing I2D")
view = req(d2.GetViewsAndLayersManager().GetViews().GetActiveView(), "active drawing view")
dc = req(ksapi.IDrawingContainer(view), "drawing container")
lib.line(dc, (20, 20), (140, 20), c.ksCSNormal)
lib.line(dc, (140, 20), (140, 80), c.ksCSNormal)
lib.line(dc, (140, 80), (20, 80), c.ksCSNormal)
lib.line(dc, (20, 80), (20, 20), c.ksCSNormal)
lib.circle(dc, 80, 50, 20, c.ksCSNormal)
req(d2.RebuildDocument(), "drawing rebuild")
cdw = lib.save(draw_doc, ROOT / "7338048_smoke_drawing.cdw")
lib.close(draw_doc)

# 4) Reopen/rebuild/type-check every native file.
stats = {}
for p, dtype in [
    (m3d, c.ksDocumentPart),
    (a3d, c.ksDocumentAssembly),
    (cdw, c.ksDocumentDrawing),
]:
    lib.native_gate(p)
    d = req(docs.Open(str(p.resolve()), True, False), f"reopen {p.name}")
    req(d.GetDocumentType() == dtype, f"wrong type {p.name}: {d.GetDocumentType()} != {dtype}")
    rec = {
        "type": int(d.GetDocumentType()),
        "size": p.stat().st_size,
        "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
        "reopen": True,
    }
    if p.suffix.lower() == ".m3d":
        top_r = req(ksapi.IKompasDocument3D(d).GetTopPart(), "reopen part top")
        req(top_r.RebuildModel(True), "reopen part rebuild")
        bodies = ksapi.IFeature(top_r).GetResultBodies()
        req(len(bodies) >= 1, "reopen part no bodies")
        req(all(b.IsSolid() for b in bodies), "reopen part nonsolid")
        rec["rebuild"] = True
        rec["bodies"] = len(bodies)
        rec["all_solid"] = True
    elif p.suffix.lower() == ".a3d":
        top_r = req(ksapi.IKompasDocument3D(d).GetTopPart(), "reopen assembly top")
        req(top_r.RebuildModel(True), "reopen assembly rebuild")
        cnt = top_r.GetParts().GetCount()
        req(cnt == 1, f"reopen assembly components {cnt}")
        rec["rebuild"] = True
        rec["components"] = cnt
    else:
        d2r = req(ksapi.IKompasDocument2D(d), "reopen I2D")
        req(d2r.RebuildDocument(), "reopen drawing rebuild")
        vc = d2r.GetViewsAndLayersManager().GetViews().GetCount()
        req(vc >= 1, "reopen drawing has no views")
        rec["rebuild"] = True
        rec["views"] = vc
    stats[p.name] = rec
    print("REOPEN_OK", p.name, json.dumps(rec, ensure_ascii=False))
    lib.close(d)

manifest = {
    "order": 7338048,
    "stage": "native smoke gate",
    "application": app.GetApplicationName(True),
    "build": app.GetBuildNumber(),
    "documents": stats,
    "result": "PASS",
}
(ROOT / "7338048_smoke_manifest.json").write_text(
    json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
)
print("RESULT=7338048_NATIVE_M3D_A3D_CDW_SMOKE_PASS")
