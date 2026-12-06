from __future__ import annotations
import json
from pathlib import Path

import ksapi
from constants import constants as c
import native_lib as lib

ROOT = Path("native7338048")
P = json.loads((ROOT / "7338048_parameters.json").read_text(encoding="utf-8"))

def main():
    app = lib.req(ksapi.GetKompas(), "KOMPAS API")
    docs = lib.req(app.GetDocuments(), "Documents")
    doc = lib.req(docs.AddWithDefaultSettings(c.ksDocumentAssembly, True), "new assembly")
    top = lib.req(ksapi.IKompasDocument3D(doc).GetTopPart(), "assembly top")
    top.SetName("7338048 - сложный зубчатый механизм с рейкой")
    parts = lib.req(top.GetParts(), "parts")

    a = float(P["gear_selection"]["center_distance_mm"])
    components = [
        ("7338048_Вал_1_ведущий.m3d", (0, 0, -5), True, "1 Ведущий вал"),
        ("7338048_Шестерня_2_z25_m4.m3d", (0, 0, 0), False, "2 Шестерня первой ступени"),
        ("7338048_Колесо_3_z59_m2.m3d", (0, 0, 30), False, "3 Колесо второй ступени"),
        ("7338048_Колесо_4_z18_m4.m3d", (a, 0, 0), False, "4 Колесо первой ступени"),
        ("7338048_Вал_5_ведомый.m3d", (a, 0, -5), True, "5 Ведомый вал"),
        ("7338048_Рейка_6_m4.m3d", (0, 50, 10), False, "6 Рейка"),
        ("7338048_Направляющая_7.m3d", (0, 50, 10), False, "7 Направляющая"),
        ("7338048_Водило_8.m3d", (0, 0, 22), False, "8 Водило"),
        ("7338048_Опора_9.m3d", (0, 0, 45), True, "9 Шарнирная опора"),
        ("7338048_Шестерня_10_z27_m2.m3d", (a, 0, 30), False, "10 Шестерня второй ступени"),
    ]

    for filename, xyz, fixed, label in components:
        src = ROOT / filename
        lib.req(src.is_file(), f"missing component {filename}")
        q = lib.req(parts.AddFromFile(str(src.resolve()), True, True), f"insert {filename}")
        q.SetName(label)
        # Place the component before fixing it. Fixing first prevents a fixed
        # component from accepting the intended placement in KOMPAS v25.
        q.SetFixed(False)
        pl = lib.req(q.GetPlacement(), f"placement {filename}")
        lib.req(pl.SetOrigin(float(xyz[0]), float(xyz[1]), float(xyz[2])), f"origin {filename}")
        try:
            upd = q.UpdatePlacement(True)
            print("PLACEMENT_UPDATE", filename, upd, xyz, flush=True)
        except Exception as e:
            print("PLACEMENT_UPDATE_EXCEPTION", filename, repr(e), xyz, flush=True)
        q.SetFixed(bool(fixed))

    lib.req(top.RebuildModel(True), "assembly rebuild")
    lib.req(parts.GetCount() == len(components), f"assembly component count {parts.GetCount()}")
    out = lib.save(doc, ROOT / "7338048_Механизм_Сборка.a3d")
    lib.close(doc)
    print("ASSEMBLY", out.name, "components", len(components), "center_distance", a)
    print("RESULT=7338048_ASSEMBLY_PASS")

if __name__ == "__main__":
    main()
