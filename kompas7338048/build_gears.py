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

def involute_outline(z, m, alpha_deg=20.0, rotation=0.0, flank_n=6, arc_n=2):
    alpha = math.radians(alpha_deg)
    r = m*z/2.0
    rb = r*math.cos(alpha)
    ra = r + m
    rf = r - 1.25*m
    half_base = math.pi/(2.0*z) + (math.tan(alpha) - alpha)
    t_a = math.sqrt((ra/rb)**2 - 1.0)
    inv_a = t_a - math.atan(t_a)
    pts = []
    for k in range(z):
        th = rotation + 2.0*math.pi*k/z
        left_root = th - half_base
        pts.append((rf*math.cos(left_root), rf*math.sin(left_root)))
        if rf < rb:
            pts.append((rb*math.cos(left_root), rb*math.sin(left_root)))
        for j in range(1, flank_n+1):
            t = t_a*j/flank_n
            rho = rb*math.sqrt(1.0+t*t)
            inv = t - math.atan(t)
            a = th - half_base + inv
            pts.append((rho*math.cos(a), rho*math.sin(a)))
        left_tip = th - half_base + inv_a
        right_tip = th + half_base - inv_a
        for j in range(1, arc_n+1):
            a = left_tip + (right_tip-left_tip)*j/arc_n
            pts.append((ra*math.cos(a), ra*math.sin(a)))
        for j in range(flank_n-1, -1, -1):
            t = t_a*j/flank_n
            rho = rb*math.sqrt(1.0+t*t)
            inv = t - math.atan(t)
            a = th + half_base - inv
            pts.append((rho*math.cos(a), rho*math.sin(a)))
        if rf < rb:
            pts.append((rf*math.cos(th+half_base), rf*math.sin(th+half_base)))
        next_left = rotation + 2.0*math.pi*(k+1)/z - half_base
        start = th + half_base
        for j in range(1, arc_n+1):
            a = start + (next_left-start)*j/arc_n
            pts.append((rf*math.cos(a), rf*math.sin(a)))
    return pts

def build_gear(app, key, filename, face_width, bore, rotation=0.0):
    g = P["gears"][key]
    z = int(g["z"]); m = float(g["m_mm"])
    doc, part, model = lib.new_part(app, f"7338048 {key} z={z} m={m}")
    with lib.sketch(model, part.GetDefaultObject(c3d.o3d_planeXOY)) as (sk, dc):
        lib.polygon(dc, involute_outline(z, m, g["pressure_angle_deg"], rotation))
    lib.extrude(model, sk, face_width, name=f"Involute gear z={z} m={m}")
    with lib.sketch(model, part.GetDefaultObject(c3d.o3d_planeXOY)) as (skh, dc):
        lib.circle(dc, 0, 0, bore/2.0, c.ksCSNormal)
    lib.extrude(model, skh, face_width+1.0, cut=True, name=f"Bore {bore} mm")
    lib.check_part(doc, filename)
    out = lib.save(doc, ROOT / filename)
    lib.close(doc)
    return out

def main():
    app = lib.req(ksapi.GetKompas(), "KOMPAS API")
    cad = P["cad"]
    g2 = P["gears"]["gear_2_first_stage_pinion"]
    g4 = P["gears"]["gear_4_first_stage_wheel"]
    g10 = P["gears"]["gear_10_second_stage_pinion"]
    g3 = P["gears"]["gear_3_second_stage_wheel"]

    files = []
    files.append(build_gear(
        app, "gear_2_first_stage_pinion", "7338048_Шестерня_2_z25_m4.m3d",
        cad["first_stage_pinion_face_width_mm"], cad["fixed_gear_bore_mm"], 0.0
    ))
    # Gap center faces the first-stage pinion along local -X.
    files.append(build_gear(
        app, "gear_4_first_stage_wheel", "7338048_Колесо_4_z18_m4.m3d",
        cad["first_stage_wheel_face_width_mm"], cad["fixed_gear_bore_mm"],
        math.pi - math.pi/int(g4["z"])
    ))
    files.append(build_gear(
        app, "gear_3_second_stage_wheel", "7338048_Колесо_3_z59_m2.m3d",
        cad["second_stage_face_width_mm"], cad["free_wheel_bore_mm"], 0.0
    ))
    # Gap center faces wheel 3 along local -X.
    files.append(build_gear(
        app, "gear_10_second_stage_pinion", "7338048_Шестерня_10_z27_m2.m3d",
        cad["second_stage_face_width_mm"], cad["fixed_gear_bore_mm"],
        math.pi - math.pi/int(g10["z"])
    ))
    print("GEARS", [p.name for p in files])
    print("RESULT=7338048_GEARS_PASS")

if __name__ == "__main__":
    main()
