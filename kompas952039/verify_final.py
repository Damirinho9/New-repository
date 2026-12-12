from __future__ import annotations
from pathlib import Path
import hashlib, json, time, zipfile

import ksapi
from constants import constants as c

NATIVE = Path("native952039").resolve()
DRAW = Path("final952039").resolve()
LOG = []

M3D = [
    "952039_Червяк_вал.m3d",
    "952039_Червячное_колесо.m3d",
    "952039_Выходной_вал.m3d",
    "952039_Шкив_ведомый.m3d",
    "952039_Крышка_подшипника.m3d",
    "952039_Корпус_нижний.m3d",
    "952039_Крышка_корпуса.m3d",
    "952039_Подшипник_30311_условный.m3d",
    "952039_Подшипник_30318_условный.m3d",
]
A3D = "952039_Редуктор_Сборка.a3d"
CDW_MIN_DIMS = {
    "952039_Редуктор_СБ_A1.cdw": 7,
    "952039_Червячное_колесо_A3.cdw": 7,
    "952039_Червяк_A3.cdw": 8,
    "952039_Вал_A3.cdw": 8,
    "952039_Шкив_A3.cdw": 6,
    "952039_Крышка_A3.cdw": 7,
}
SPW = "952039_Спецификация.spw"

def req(v, msg):
    if v is None or (isinstance(v, bool) and not v):
        raise RuntimeError(msg)
    return v

def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.append(s)

def native_gate(path):
    p = Path(path)
    req(p.is_file() and p.stat().st_size > 1024, f"{p}: missing/small")
    req(zipfile.is_zipfile(p), f"{p.name}: not modern native KOMPAS container")
    with zipfile.ZipFile(p) as z:
        req(z.testzip() is None, f"{p.name}: CRC error")
        names = set(z.namelist())
        req({"Contents", "FileInfo"} <= names, f"{p.name}: core members missing")
    return p

def close(doc):
    try:
        doc.Close(c.kdDoNotSaveChanges)
    except Exception:
        pass

def count_dims(d2):
    views = d2.GetViewsAndLayersManager().GetViews()
    total = 0
    for i in range(views.GetCount()):
        v = ksapi.IView(views.GetItem(i))
        sc = ksapi.ISymbols2DContainer(v)
        total += sc.GetLineDimensions().GetCount()
        total += sc.GetDiametralDimensions().GetCount()
        total += sc.GetRadialDimensions().GetCount()
        total += sc.GetAngleDimensions().GetCount()
    return total

def verify_part(app, name):
    p = native_gate(NATIVE / name)
    d = req(app.GetDocuments().Open(str(p), True, False), f"open {name}")
    req(d.GetDocumentType() == c.ksDocumentPart, f"{name}: wrong type")
    top = req(ksapi.IKompasDocument3D(d).GetTopPart(), f"{name}: top")
    req(top.RebuildModel(True), f"{name}: rebuild")
    bodies = ksapi.IFeature(top).GetResultBodies()
    req(len(bodies) >= 1, f"{name}: no solid bodies")
    for b in bodies:
        req(b.IsSolid(), f"{name}: non-solid body")
    rec = {"type": "m3d", "bodies": len(bodies), "size": p.stat().st_size}
    close(d)
    log("PART_OK", name, rec)
    return rec

def verify_assembly(app):
    p = native_gate(NATIVE / A3D)
    d = req(app.GetDocuments().Open(str(p), True, False), "open assembly")
    req(d.GetDocumentType() == c.ksDocumentAssembly, "assembly wrong type")
    top = req(ksapi.IKompasDocument3D(d).GetTopPart(), "assembly top")
    req(top.RebuildModel(True), "assembly rebuild")
    count = top.GetParts().GetCount()
    req(count == 12, f"assembly component count {count} != 12")
    rec = {"type": "a3d", "components": count, "size": p.stat().st_size}
    close(d)
    log("ASSEMBLY_OK", rec)
    return rec

def verify_drawing(app, name, minimum):
    p = native_gate(DRAW / name)
    d = req(app.GetDocuments().Open(str(p), True, False), f"open {name}")
    req(d.GetDocumentType() == c.ksDocumentDrawing, f"{name}: wrong type")
    d2 = req(ksapi.IKompasDocument2D(d), f"{name}: I2D")
    req(d2.RebuildDocument(), f"{name}: rebuild")
    dims = count_dims(d2)
    req(dims >= minimum, f"{name}: only {dims} dimensions")
    pdf = p.with_suffix(".pdf")
    req(pdf.is_file() and pdf.stat().st_size > 2000, f"{name}: PDF missing/small")
    rec = {
        "type": "cdw",
        "dimensions": dims,
        "size": p.stat().st_size,
        "pdf_size": pdf.stat().st_size,
    }
    close(d)
    log("DRAWING_OK", name, rec)
    return rec

def verify_spec(app):
    p = native_gate(NATIVE / SPW)
    d = req(app.GetDocuments().Open(str(p), True, False), "open specification")
    req(d.GetDocumentType() == c.ksDocumentSpecification, "spec wrong type")
    sp = ksapi.ISpecificationDocument(d)
    rebuild = sp.RebuildDocument()
    req(not sp.IsCrossed(), "spec marked for rebuild")
    desc = req(sp.GetSpecificationDescriptions().GetActive(), "spec active description")
    rows = desc.GetBaseObjects().GetCount()
    req(rows >= 20, f"spec rows {rows} < 20")
    pdf = p.with_suffix(".pdf")
    req(pdf.is_file() and pdf.stat().st_size > 2000, "spec PDF missing/small")
    rec = {"type": "spw", "rows": rows, "rebuild": bool(rebuild),
           "size": p.stat().st_size, "pdf_size": pdf.stat().st_size}
    close(d)
    log("SPEC_OK", rec)
    return rec

def main():
    app = None
    for _ in range(60):
        app = ksapi.GetKompas()
        if app is not None:
            break
        time.sleep(1)
    req(app, "KOMPAS API")
    try:
        app.SetHideMessage(c.ksHideMessageYes)
    except Exception:
        pass
    log("APP", app.GetApplicationName(True), app.GetBuildNumber())

    report = {"order": 952039, "files": {}}
    for name in M3D:
        report["files"][name] = verify_part(app, name)
    report["files"][A3D] = verify_assembly(app)
    for name, minimum in CDW_MIN_DIMS.items():
        report["files"][name] = verify_drawing(app, name, minimum)
    report["files"][SPW] = verify_spec(app)

    # Hash only deliverable native sources and viewing PDFs.
    for name in list(M3D) + [A3D, SPW]:
        p = NATIVE / name
        report["files"][name]["sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()
    for name in CDW_MIN_DIMS:
        p = DRAW / name
        report["files"][name]["sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()

    Path("logs").mkdir(exist_ok=True)
    Path("logs/952039_final_verify.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    Path("logs/952039_final_verify.log").write_text(
        "\n".join(LOG) + "\nRESULT=FINAL_952039_VERIFY_PASS\n",
        encoding="utf-8")
    print("RESULT=FINAL_952039_VERIFY_PASS")

if __name__ == "__main__":
    main()
