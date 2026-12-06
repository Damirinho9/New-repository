from __future__ import annotations
import json
import math
from pathlib import Path

ROOT = Path("native7338048")
ROOT.mkdir(parents=True, exist_ok=True)

SOURCE = {
    "order": 7338048,
    "variant": 3,
    "input_speed_deg_s": 26.0,
    "rack_rotation_deg": 90.0,
    "first_stage_pinion_pitch_diameter_mm": 100.0,
    "rack_specified_displacement_mm": 45.0,
    "moved_mass_kg": 3.0,
    "pressure_angle_deg": 20.0,
}

# The method sheet is internally inconsistent: its table calls 45 mm a displacement,
# while the worked example later treats 45 mm as a terminal overhang after assuming
# an initial overhang of d/2. For variant 3, blindly copying that example would give
# 50 -> 45 mm, i.e. -5 mm translation and an overall ratio < 1, contradicting the
# method's own alpha_input >= alpha_carrier / reducer condition. Therefore 45 mm is
# treated as the actual translational displacement specified by the variant table.
d1 = SOURCE["first_stage_pinion_pitch_diameter_mm"]
alpha_carrier = SOURCE["rack_rotation_deg"]
s_translation = SOURCE["rack_specified_displacement_mm"]
s_wrap = math.pi * d1 * alpha_carrier / 360.0
s_total = s_translation + s_wrap
alpha_input = 360.0 * s_total / (math.pi * d1)
i_required = alpha_input / alpha_carrier

input_deg_s = SOURCE["input_speed_deg_s"]
input_rad_s = math.radians(input_deg_s)
input_rpm = input_deg_s / 6.0
actuation_time_s = alpha_input / input_deg_s
carrier_deg_s = alpha_carrier / actuation_time_s
carrier_rad_s = math.radians(carrier_deg_s)
carrier_rpm = carrier_deg_s / 6.0
rack_relative_speed_mm_s = input_rad_s * (d1 / 2.0)

# Standard modules listed in the method sheet.
MODULES = [1, 1.125, 1.25, 1.375, 1.5, 1.75, 2, 2.25, 2.5, 2.75, 3, 3.5, 4, 4.5, 5, 5.5, 6, 7, 8, 9, 10, 11]

candidates = []
for m1 in MODULES:
    z1f = d1 / m1
    if abs(z1f - round(z1f)) > 1e-9:
        continue
    z1 = int(round(z1f))
    if not (17 <= z1 <= 150):
        continue
    for z2 in range(17, 151):
        da2 = m1 * (z2 + 2)
        # Conservative clearance criterion derived from section 2.2 of the method.
        rack_clear = da2 <= d1 - m1 + 1e-9
        if not rack_clear:
            continue
        for m2 in MODULES:
            zsum2 = m1 * (z1 + z2) / m2
            if abs(zsum2 - round(zsum2)) > 1e-9:
                continue
            zsum2 = int(round(zsum2))
            for z3 in range(17, 151):
                z4 = zsum2 - z3
                if not (17 <= z4 <= 150):
                    continue
                d4 = m2 * z4
                if d4 <= d1:
                    continue
                i_actual = (z2 * z4) / (z1 * z3)
                err_pct = abs(i_actual - i_required) / i_required * 100.0
                a1 = m1 * (z1 + z2) / 2.0
                a2 = m2 * (z3 + z4) / 2.0
                if abs(a1 - a2) > 1e-9:
                    continue
                candidates.append({
                    "m1": m1, "z1": z1, "z2": z2,
                    "m2": m2, "z3": z3, "z4": z4,
                    "i_actual": i_actual, "error_pct": err_pct,
                    "center_distance_mm": a1,
                    "d1_mm": m1*z1, "d2_mm": m1*z2,
                    "d3_mm": m2*z3, "d4_mm": m2*z4,
                    "da2_mm": da2,
                })

# Engineering choice: large first-stage module, no undercut, compact tooth counts,
# exact coaxiality without profile shift, second-stage wheel larger than d1,
# and ratio error far below 0.1%.
chosen = next(
    c for c in candidates
    if c["m1"] == 4 and c["z1"] == 25 and c["z2"] == 18
    and c["m2"] == 2 and c["z3"] == 27 and c["z4"] == 59
)
assert chosen["error_pct"] < 0.1

alpha = math.radians(SOURCE["pressure_angle_deg"])
def gear_geom(m, z):
    d = m*z
    return {
        "m_mm": m,
        "z": z,
        "d_mm": d,
        "da_mm": d + 2*m,
        "df_mm": d - 2.5*m,
        "db_mm": d*math.cos(alpha),
        "pitch_radius_mm": d/2,
        "addendum_mm": m,
        "dedendum_mm": 1.25*m,
        "whole_depth_mm": 2.25*m,
        "circular_pitch_mm": math.pi*m,
        "tooth_thickness_pitch_mm": math.pi*m/2,
        "pressure_angle_deg": SOURCE["pressure_angle_deg"],
        "profile_shift": 0.0,
    }

gears = {
    "gear_2_first_stage_pinion": gear_geom(chosen["m1"], chosen["z1"]),
    "gear_4_first_stage_wheel": gear_geom(chosen["m1"], chosen["z2"]),
    "gear_10_second_stage_pinion": gear_geom(chosen["m2"], chosen["z3"]),
    "gear_3_second_stage_wheel": gear_geom(chosen["m2"], chosen["z4"]),
}

p_rack = math.pi * chosen["m1"]
rack_teeth = math.ceil(s_total / p_rack + 0.5)
rack_tooth_length = (rack_teeth - 0.5) * p_rack
rack = {
    "module_mm": chosen["m1"],
    "pressure_angle_deg": SOURCE["pressure_angle_deg"],
    "pitch_mm": p_rack,
    "tooth_thickness_pitch_mm": p_rack/2,
    "addendum_mm": chosen["m1"],
    "dedendum_mm": 1.25*chosen["m1"],
    "whole_depth_mm": 2.25*chosen["m1"],
    "minimum_teeth_from_travel": rack_teeth,
    "toothed_length_mm": rack_tooth_length,
    "model_face_width_mm": 10.0,
    "model_back_height_mm": 12.0,
}

i_actual = chosen["i_actual"]
carrier_angle_actual_for_target_input = alpha_input / i_actual
input_angle_for_exact_90 = alpha_carrier * i_actual
rack_travel_for_exact_90 = math.pi*d1*input_angle_for_exact_90/360.0

payload = {
    "source": SOURCE,
    "interpretation": {
        "rack_45mm": "actual translational displacement from the variant table",
        "rejected_alternative": "45 mm as terminal overhang with initial overhang d/2 = 50 mm",
        "reason": "the rejected reading gives -5 mm translation and i < 1, inconsistent with the method's reducer condition",
    },
    "kinematics": {
        "wrap_compensation_mm": s_wrap,
        "translation_mm": s_translation,
        "total_rack_relative_travel_mm": s_total,
        "input_rotation_deg": alpha_input,
        "required_total_ratio": i_required,
        "input_speed_deg_s": input_deg_s,
        "input_speed_rad_s": input_rad_s,
        "input_speed_rpm": input_rpm,
        "actuation_time_s": actuation_time_s,
        "carrier_speed_deg_s": carrier_deg_s,
        "carrier_speed_rad_s": carrier_rad_s,
        "carrier_speed_rpm": carrier_rpm,
        "rack_relative_speed_mm_s": rack_relative_speed_mm_s,
    },
    "gear_selection": {
        "chosen": chosen,
        "first_stage_ratio_z2_over_z1": chosen["z2"]/chosen["z1"],
        "second_stage_ratio_z4_over_z3": chosen["z4"]/chosen["z3"],
        "actual_total_ratio": i_actual,
        "ratio_error_pct": chosen["error_pct"],
        "carrier_angle_actual_for_target_input_deg": carrier_angle_actual_for_target_input,
        "input_angle_for_exact_90_deg": input_angle_for_exact_90,
        "rack_relative_travel_for_exact_90_mm": rack_travel_for_exact_90,
        "center_distance_mm": chosen["center_distance_mm"],
        "coaxiality_error_mm": 0.0,
        "top_candidates": sorted(candidates, key=lambda x: x["error_pct"])[:20],
    },
    "gears": gears,
    "rack": rack,
    "loads": {
        "moved_mass_kg": SOURCE["moved_mass_kg"],
        "weight_N": SOURCE["moved_mass_kg"]*9.80665,
        "note": "Weight is not automatically treated as rack resistance because load direction and friction are not specified.",
    },
    "cad": {
        "first_stage_pinion_face_width_mm": 20.0,
        "first_stage_wheel_face_width_mm": 10.0,
        "second_stage_face_width_mm": 10.0,
        "shaft_diameter_mm": 20.0,
        "free_wheel_bore_mm": 22.0,
        "fixed_gear_bore_mm": 20.0,
    },
}

out = ROOT / "7338048_parameters.json"
out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(payload, ensure_ascii=False, indent=2))
print("RESULT=7338048_CALC_PASS")
