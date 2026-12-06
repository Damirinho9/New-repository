from __future__ import annotations
import hashlib
import json
from pathlib import Path
import shutil

import ksapi
from constants import constants as c
import native_lib as lib

ROOT = Path("native7338048").resolve()

M3D = [
    "7338048_Вал_1_ведущий.m3d",
    "7338048_Шестерня_2_z25_m4.m3d",
    "7338048_Колесо_3_z59_m2.m3d",
    "7338048_Колесо_4_z18_m4.m3d",
    "7338048_Вал_5_ведомый.m3d",
    "7338048_Рейка_6_m4.m3d",
    "7338048_Направляющая_7.m3d",
    "7338048_Водило_8.m3d",
    "7338048_Опора_9.m3d",
    "7338048_Шестерня_10_z27_m2.m3d",
]
A3D = ["7338048_Механизм_Сборка.a3d"]
CDW = ["7338048_Кинематическая_схема.cdw", "7338048_Рейка_чертеж.cdw", "7338048_Положения_механизма.cdw", "7338048_Траектория_точки.cdw", "7338048_План_скоростей.cdw", "7338048_План_ускорений.cdw", "7338048_Силовая_схема.cdw"]

def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def verify_file(app, p):
    p = Path(p)
    lib.native_gate(p)
    docs = lib.req(app.GetDocuments(), "Documents")
    d = lib.req(docs.Open(str(p.resolve()), True, False), f"open {p.name}")
    ext = p.suffix.lower()
    expected = {
        ".m3d": c.ksDocumentPart,
        ".a3d": c.ksDocumentAssembly,
        ".cdw": c.ksDocumentDrawing,
    }[ext]
    lib.req(d.GetDocumentType() == expected, f"wrong type {p.name}")
    rec = {
        "type": int(d.GetDocumentType()),
        "size": p.stat().st_size,
        "sha256": sha256(p),
        "reopen": True,
    }
    if ext == ".m3d":
        top = lib.req(ksapi.IKompasDocument3D(d).GetTopPart(), "part top")
        lib.req(top.RebuildModel(True), f"rebuild {p.name}")
        bodies = ksapi.IFeature(top).GetResultBodies()
        lib.req(len(bodies) >= 1, f"no bodies {p.name}")
        lib.req(all(b.IsSolid() for b in bodies), f"nonsolid {p.name}")
        rec["rebuild"] = True
        rec["bodies"] = len(bodies)
        rec["all_solid"] = True
    elif ext == ".a3d":
        top = lib.req(ksapi.IKompasDocument3D(d).GetTopPart(), "assembly top")
        lib.req(top.RebuildModel(True), f"rebuild {p.name}")
        cnt = top.GetParts().GetCount()
        lib.req(cnt == 10, f"assembly components {cnt} != 10")
        rec["rebuild"] = True
        rec["components"] = cnt
    else:
        d2 = lib.req(ksapi.IKompasDocument2D(d), "I2D")
        lib.req(d2.RebuildDocument(), f"rebuild {p.name}")
        views = d2.GetViewsAndLayersManager().GetViews().GetCount()
        lib.req(views >= 1, f"no views {p.name}")
        rec["rebuild"] = True
        rec["views"] = views
    lib.close(d)
    print("VERIFY_OK", p.name, json.dumps(rec, ensure_ascii=False))
    return rec

def portability_check(app):
    portable = Path("portable7338048").resolve()
    hidden = Path("native7338048_hidden_for_portability").resolve()
    if portable.exists():
        shutil.rmtree(portable)
    if hidden.exists():
        shutil.rmtree(hidden)
    portable.mkdir(parents=True)
    for name in M3D + A3D + CDW:
        shutil.copy2(ROOT / name, portable / name)

    # Hide the original source directory so successful rebuild cannot rely on
    # absolute paths back to the build directory.
    ROOT.rename(hidden)
    ok = False
    try:
        docs = lib.req(app.GetDocuments(), "Documents")
        assy = portable / A3D[0]
        d = lib.req(docs.Open(str(assy), True, False), "open portable assembly")
        lib.req(d.GetDocumentType() == c.ksDocumentAssembly, "portable wrong type")
        top = lib.req(ksapi.IKompasDocument3D(d).GetTopPart(), "portable top")
        lib.req(top.RebuildModel(True), "portable rebuild")
        cnt = top.GetParts().GetCount()
        lib.req(cnt == 10, f"portable components {cnt} != 10")
        lib.close(d)
        ok = True
        print("PORTABILITY_OK", cnt)
    finally:
        hidden.rename(ROOT)
        shutil.rmtree(portable, ignore_errors=True)
    return ok

def main():
    app = lib.req(ksapi.GetKompas(), "KOMPAS API")
    stats = {}
    for name in M3D + A3D + CDW:
        p = ROOT / name
        lib.req(p.is_file(), f"missing {name}")
        stats[name] = verify_file(app, p)

    portable = portability_check(app)
    params = ROOT / "7338048_parameters.json"
    lib.req(params.is_file(), "missing parameters json")
    manifest = {
        "order": 7338048,
        "application": app.GetApplicationName(True),
        "build": app.GetBuildNumber(),
        "verification": "save -> native gate -> close -> reopen -> rebuild",
        "portable_copy_rebuild": portable,
        "assembly_expected_components": 10,
        "shared_parameter_source": params.name,
        "parameters_sha256": sha256(params),
        "documents": stats,
        "result": "PASS",
    }
    (ROOT / "7338048_native_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("RESULT=7338048_NATIVE_VERIFY_PASS")

if __name__ == "__main__":
    main()
