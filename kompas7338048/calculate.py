from __future__ import annotations
import json
import math
from pathlib import Path

SOURCE = {
    "order": 7338048,
    "variant": 3,
    "input_speed_deg_s": 26.0,
    "rack_rotation_deg": 90.0,
    "first_stage_pinion_pitch_diameter_mm": 100.0,
    "rack_specified_displacement_mm": 45.0,
    "moved_mass_kg": 3.0,
}

derived = {
    "input_speed_rad_s": math.radians(SOURCE["input_speed_deg_s"]),
    "input_speed_rpm": SOURCE["input_speed_deg_s"] / 6.0,
    "quarter_pitch_arc_mm": math.pi * SOURCE["first_stage_pinion_pitch_diameter_mm"] * SOURCE["rack_rotation_deg"] / 360.0,
    "weight_N": SOURCE["moved_mass_kg"] * 9.80665,
}

payload = {
    "source": SOURCE,
    "directly_derived": derived,
    "interpretation_status": {
        "rack_displacement": "UNRESOLVED",
        "note": (
            "The method sheet uses 45 mm both as a table displacement and, in its example, "
            "as a terminal overhang. Do not freeze transmission geometry until this ambiguity "
            "is resolved from the method sheet and checked against the variant-3 geometry."
        ),
    },
}

out = Path("kompas7338048/7338048_input_parameters.json")
out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(payload, ensure_ascii=False, indent=2))
print("RESULT=7338048_INPUT_PARAMETERS_READY")
