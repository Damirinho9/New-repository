from __future__ import annotations
from pathlib import Path
import math, sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import ksapi
from constants3d import constants as c3d
import build_native as bn
import native_lib as lib

FEATURES = {}

def req(v, msg):
    return bn.req(v, msg)

def log(*a):
    bn.log(*a)

def extrude_draft(m, sk, depth, cut=False, reverse=False, name="Экструзия"):
    op = req(m.GetExtrusions().Add(c3d.o3d_cutExtrusion if cut else c3d.o3d_bossExtrusion),
             "extrusion")
    op.SetName(name)
    op.SetProfiles([sk])
    op.SetDirection(c3d.dtReverse if (cut ^ reverse) else c3d.dtNormal)
    req(op.SetSideParameters(not (cut ^ reverse), c3d.etBlind, float(depth), 0.0, False, None),
        f"{name}: params")
    req(op.Update(), f"{name}: update")
    return op

def offset_plane(part, base_const, offset, name):
    aux = ksapi.IAuxiliaryGeomContainer(part)
    planes = req(aux.GetPlanes3D(), "planes3d")
    raw = req(planes.Add(c3d.o3d_planeOffset), "offset plane")
    pl = ksapi.IPlane3DByOffset(raw)
    pl.SetName(name)
    pl.SetBasePlane(req(part.GetDefaultObject(base_const), "base plane"))
    pl.SetOffset(abs(float(offset)))
    pl.SetDirection(bool(offset >= 0))
    req(pl.Update(), f"offset plane {name}")
    return raw

def cut_external_keyway(m, p, axis, start, length, radius, width, depth, name):
    base_const = c3d.o3d_planeYOZ if axis == "X" else c3d.o3d_planeXOZ
    plane = p.GetDefaultObject(base_const) if abs(start) < 1e-9 else offset_plane(
        p, base_const, start, name + "_plane")
    with lib.sketch(m, plane) as (sk, dc):
        lib.add_rect(dc, -width/2, radius-depth, width/2, radius+2.0)
    extrude_draft(m, sk, length, cut=True, reverse=False, name=name)
    log("KEYWAY_EXT_OK", name, axis, start, length, width, depth)

def cut_internal_keyway(m, p, axis, start, length, bore_radius, width, depth, name):
    base_const = c3d.o3d_planeYOZ if axis == "X" else c3d.o3d_planeXOZ
    plane = p.GetDefaultObject(base_const) if abs(start) < 1e-9 else offset_plane(
        p, base_const, start, name + "_plane")
    with lib.sketch(m, plane) as (sk, dc):
        # The bore already removes r < bore_radius. This rectangle removes the
        # keyway radially outward into the hub.
        lib.add_rect(dc, -width/2, bore_radius-1.0, width/2, bore_radius+depth)
    extrude_draft(m, sk, length, cut=True, reverse=False, name=name)
    log("KEYWAY_INT_OK", name, axis, start, length, width, depth)

def build_worm(app):
    doc, p, m = lib.new_part(app, "952039 - Вал-червяк")
    segs = [
        (-205, -125, 22.5),
        (-125, -60, 27.5),
        (-60, 150, 75.0),
        (150, 215, 27.5),
        (215, 285, 22.5),
    ]
    bn.revolve_axis(m, p, bn.profile_x(segs), "Основной профиль червяка",
                    c3d.o3d_axisOX, False)
    cut_external_keyway(m, p, "X", -200.0, 70.0, 22.5, 14.0, 4.5,
                        "Шпоночный паз 14x9x70")
    FEATURES["worm_keyway"] = True
    return bn.finish_part(doc, "worm_final", bn.ROOT / "952039_Червяк_вал.m3d")

def build_shaft(app):
    doc, p, m = lib.new_part(app, "952039 - Вал выходной")
    segs = [
        (-220, -130, 42.5),
        (-130, -60, 45.0),
        (-60, 60, 50.0),
        (60, 130, 45.0),
        (130, 220, 42.5),
    ]
    bn.revolve_axis(m, p, bn.profile_y(segs), "Ступенчатый вал",
                    c3d.o3d_axisOY, False)
    cut_external_keyway(m, p, "Y", -55.0, 110.0, 50.0, 28.0, 8.0,
                        "Шпоночный паз колеса 28x16")
    FEATURES["shaft_keyway"] = True
    return bn.finish_part(doc, "shaft_final", bn.ROOT / "952039_Выходной_вал.m3d")

def build_wheel(app):
    doc, p, m = lib.new_part(app, "952039 - Червячное колесо")
    bn.annular_y(m, p, 50.0, 95.0, -55.0, 55.0, "Ступица")
    bn.annular_y(m, p, 88.0, 245.0, -12.0, 12.0, "Диск")
    bn.annular_y(m, p, 220.0, bn.P["wheel_da"]/2, -55.0, 55.0, "Венец")
    cut_internal_keyway(m, p, "Y", -55.0, 110.0, 50.0, 28.0, 8.0,
                        "Шпоночный паз ступицы 28x16")
    FEATURES["wheel_keyway"] = True
    return bn.finish_part(doc, "wheel_final", bn.ROOT / "952039_Червячное_колесо.m3d")

def build_pulley(app):
    doc, p, m = lib.new_part(app, "952039 - Шкив ведомый трехручьевой")
    rin = bn.P["pulley_bore"] / 2
    rout = bn.P["pulley_d"] / 2
    xs = [-39, -34, -31, -24, -17, -14, -10, -7, 0, 7, 10, 14, 17, 24, 31, 34, 39]
    outer = []
    for x in xs:
        d = min(abs(x+24), abs(x), abs(x-24))
        rr = rout - 12.0 * max(0.0, 1.0-d/7.0)
        outer.append((x, rr))
    pts = [(-39, rin)] + outer + [(39, rin)]
    bn.revolve_axis(m, p, pts, "Три ручья профиля Б", c3d.o3d_axisOX, True)
    cut_internal_keyway(m, p, "X", -35.0, 70.0, rin, 14.0, 4.5,
                        "Шпоночный паз ступицы 14x9x70")
    FEATURES["pulley_keyway"] = True
    return bn.finish_part(doc, "pulley_final", bn.ROOT / "952039_Шкив_ведомый.m3d")

def build_cover(app):
    doc, p, m = lib.new_part(app, "952039 - Крышка подшипника выходного вала")
    bn.annular_y(m, p, 47.0, 122.5, 0.0, 18.0, "Фланец")
    bn.annular_y(m, p, 47.0, 99.0, -8.0, 1.0, "Центрирующий поясок")

    # Six native through holes Ø13 on PCD Ø210. Plane XOZ is the flange face.
    with lib.sketch(m, p.GetDefaultObject(c3d.o3d_planeXOZ)) as (sk, dc):
        for j in range(6):
            a = 2 * math.pi * j / 6
            lib.circle(dc, 105.0*math.cos(a), 105.0*math.sin(a), 6.5)
    # Flange extends from y=0 to +18; reverse=True selects the opposite side
    # from the cut default and traverses the flange thickness.
    extrude_draft(m, sk, 20.0, cut=True, reverse=True,
                  name="6 отверстий Ø13 на Ø210")
    FEATURES["cover_bolt_holes"] = True
    return bn.finish_part(doc, "cover_final", bn.ROOT / "952039_Крышка_подшипника.m3d")

_original_build_assembly = bn.build_assembly

def build_assembly(app, components):
    comps = list(components)
    # Existing assembly had one output-bearing cover. Add the opposite cover,
    # same native part and same axis, to make the output support symmetric.
    cover = next((x for x in comps if x[3] == "Крышка подшипника"), None)
    if cover is not None:
        src, _, _, _ = cover
        comps.append((src, (0, -215, bn.P["wheel_z"]), False,
                      "Крышка подшипника передняя"))
    FEATURES["assembly_second_output_cover"] = bool(cover)
    return _original_build_assembly(app, comps)

def main():
    # Override only the components that need December engineering detail.
    bn.build_worm = build_worm
    bn.build_shaft = build_shaft
    bn.build_wheel = build_wheel
    bn.build_pulley = build_pulley
    bn.build_cover = build_cover
    bn.build_assembly = build_assembly
    bn.main()

    # Append a concise internal feature gate to the build log. It is not packed
    # into the submission ZIP, but makes the CI fail visibly if a patch regresses.
    required = [
        "worm_keyway", "shaft_keyway", "wheel_keyway",
        "pulley_keyway", "cover_bolt_holes", "assembly_second_output_cover",
    ]
    missing = [k for k in required if not FEATURES.get(k)]
    if missing:
        raise RuntimeError("Missing final model features: " + ", ".join(missing))
    print("RESULT=NATIVE_952039_FINAL_FEATURES_PASS")
    print("FEATURES", FEATURES)

if __name__ == "__main__":
    main()
