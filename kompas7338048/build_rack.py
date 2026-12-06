from __future__ import annotations
import json
import math
from pathlib import Path

import ksapi
from constants import constants as c
from constants3d import constants as c3d
import native_lib as lib

ROOT = Path("native7338048")
P = json.loads((ROOT / "7338048_parameters.json").read_text(encoding="utf-8"))

def rack_surface_points(length, teeth, module, alpha_deg):
    p = math.pi*module
    add = module
    ded = 1.25*module
    alpha = math.radians(alpha_deg)
    tip_half = p/4.0 - add*math.tan(alpha)
    root_half = p/4.0 + ded*math.tan(alpha)
    xmin, xmax = -length/2.0, length/2.0
    centers = [(k-(teeth-1)/2.0)*p for k in range(teeth)]
    xs = {xmin, xmax}
    for c0 in centers:
        for dx in (-root_half, -tip_half, tip_half, root_half):
            x = c0+dx
            if xmin < x < xmax:
                xs.add(x)
    xs = sorted(xs)

    def y_at(x):
        # nearest tooth center in the infinite periodic rack.
        k = round(x/p)
        candidates = [k*p, (k-1)*p, (k+1)*p]
        c0 = min(candidates, key=lambda q: abs(x-q))
        u = abs(x-c0)
        if u <= tip_half:
            return -add
        if u <= root_half:
            f = (u-tip_half)/(root_half-tip_half)
            return -add + f*(add+ded)
        return ded

    return [(x, y_at(x)) for x in xs]

def main():
    app = lib.req(ksapi.GetKompas(), "KOMPAS API")
    rp = P["rack"]
    length = float(rp["toothed_length_mm"])
    teeth = int(rp["minimum_teeth_from_travel"])
    m = float(rp["module_mm"])
    back = float(rp["model_back_height_mm"])
    face = float(rp["model_face_width_mm"])
    surf = rack_surface_points(length, teeth, m, rp["pressure_angle_deg"])
    ded = 1.25*m
    base_y = ded + back

    profile = surf + [(length/2.0, base_y), (-length/2.0, base_y)]
    doc, part, model = lib.new_part(app, f"7338048 rack m={m} z~{teeth}")
    with lib.sketch(model, part.GetDefaultObject(c3d.o3d_planeXOY)) as (sk, dc):
        lib.polygon(dc, profile)
    lib.extrude(model, sk, face, name="Involute-compatible straight rack")
    lib.check_part(doc, "rack")
    out = lib.save(doc, ROOT / "7338048_Рейка_6_m4.m3d")
    lib.close(doc)
    print("RACK", out.name, "length", length, "teeth", teeth)
    print("RESULT=7338048_RACK_PASS")

if __name__ == "__main__":
    main()
