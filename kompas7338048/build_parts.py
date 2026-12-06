from __future__ import annotations
import json
from pathlib import Path

import ksapi
from constants import constants as c
from constants3d import constants as c3d
import native_lib as lib

ROOT = Path("native7338048")
P = json.loads((ROOT / "7338048_parameters.json").read_text(encoding="utf-8"))

def cylinder(app, name, filename, diameter, length):
    doc, part, model = lib.new_part(app, name)
    with lib.sketch(model, part.GetDefaultObject(c3d.o3d_planeXOY)) as (sk, dc):
        lib.circle(dc, 0, 0, diameter/2.0, c.ksCSNormal)
    lib.extrude(model, sk, length, name=name)
    lib.check_part(doc, name)
    out = lib.save(doc, ROOT / filename)
    lib.close(doc)
    return out

def build_carrier(app):
    doc, part, model = lib.new_part(app, "7338048 water carrier 8")
    # Radial arm plus cross-member carrying the rack guide.
    lib.box(model, part, -8, -8, 8, 55, 5, "Carrier radial arm")
    lib.box(model, part, -70, 45, 70, 55, 5, "Carrier guide beam")
    with lib.sketch(model, part.GetDefaultObject(c3d.o3d_planeXOY)) as (sk, dc):
        lib.circle(dc, 0, 0, 15, c.ksCSNormal)
    lib.extrude(model, sk, 5, name="Carrier hub")
    lib.check_part(doc, "carrier")
    out = lib.save(doc, ROOT / "7338048_Водило_8.m3d")
    lib.close(doc)
    return out

def build_guide(app):
    doc, part, model = lib.new_part(app, "7338048 rack guide 7")
    # U-shaped frame around the rack body. Coordinates are local to the rack pitch line.
    lib.box(model, part, -70, 3, 70, 20, 10, "Guide outer")
    with lib.sketch(model, part.GetDefaultObject(c3d.o3d_planeXOY)) as (sk, dc):
        lib.add_rect(dc, -65, 5, 65, 18)
    lib.extrude(model, sk, 11, cut=True, name="Rack sliding slot")
    lib.check_part(doc, "guide")
    out = lib.save(doc, ROOT / "7338048_Направляющая_7.m3d")
    lib.close(doc)
    return out

def build_support(app):
    doc, part, model = lib.new_part(app, "7338048 hinge support 9")
    with lib.sketch(model, part.GetDefaultObject(c3d.o3d_planeXOY)) as (sk, dc):
        lib.circle(dc, 0, 0, 20, c.ksCSNormal)
    lib.extrude(model, sk, 8, name="Support body")
    with lib.sketch(model, part.GetDefaultObject(c3d.o3d_planeXOY)) as (skh, dc):
        lib.circle(dc, 0, 0, 11, c.ksCSNormal)
    lib.extrude(model, skh, 9, cut=True, name="Support bore")
    lib.check_part(doc, "support")
    out = lib.save(doc, ROOT / "7338048_Опора_9.m3d")
    lib.close(doc)
    return out

def main():
    app = lib.req(ksapi.GetKompas(), "KOMPAS API")
    d = float(P["cad"]["shaft_diameter_mm"])
    files = [
        cylinder(app, "7338048 leading shaft 1", "7338048_Вал_1_ведущий.m3d", d, 60.0),
        cylinder(app, "7338048 driven shaft 5", "7338048_Вал_5_ведомый.m3d", d, 60.0),
        build_carrier(app),
        build_guide(app),
        build_support(app),
    ]
    print("PARTS", [p.name for p in files])
    print("RESULT=7338048_PARTS_PASS")

if __name__ == "__main__":
    main()
