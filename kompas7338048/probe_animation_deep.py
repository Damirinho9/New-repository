from __future__ import annotations
import inspect
import json
import pathlib
import shutil
import time

import ksapi
from constants import constants as c
from constants3d import constants as c3d

ROOT = pathlib.Path("native7338048").resolve()
TEST = pathlib.Path("animation7338048_probe").resolve()
TEST.mkdir(parents=True, exist_ok=True)

def pr(*a):
    print(*a, flush=True)

def trycall(label, fn):
    try:
        v = fn()
        pr("OK", label, repr(v), "TYPE", type(v))
        return v
    except Exception as e:
        pr("ERR", label, type(e).__name__, repr(e))
        return None

app = None
for _ in range(60):
    try:
        app = ksapi.GetKompas()
    except Exception:
        app = None
    if app is not None:
        break
    time.sleep(1)
if app is None:
    raise RuntimeError("KOMPAS API unavailable")

pr("APP", app.GetApplicationName(True), app.GetBuildNumber())
docs = app.GetDocuments()

# Copy complete native set so experiments never touch the known-good source.
for p in ROOT.glob("*"):
    if p.is_file():
        shutil.copy2(p, TEST / p.name)

assy_path = TEST / "7338048_Механизм_Сборка.a3d"
doc = docs.Open(str(assy_path), True, False)
if doc is None:
    raise RuntimeError("cannot open assembly probe copy")
d3 = ksapi.IKompasDocument3D(doc)
top = d3.GetTopPart()
parts = top.GetParts()
pr("TOP", top.GetName(), "PARTS_COUNT", parts.GetCount())
pr("PARTS_CLASS", type(parts), type(parts).__name__)
pr("PARTS_METHODS", [n for n in dir(parts) if not n.startswith("_")])
try:
    pr("PARTS_SOURCE", inspect.getsource(type(parts))[:30000])
except Exception as e:
    pr("PARTS_SOURCE_ERR", repr(e))

# Discover a working indexed getter without assuming wrapper naming.
getters = ["GetPart", "GetByIndex", "GetModelObject", "Item", "GetItem", "GetObject"]
components = []
for i in range(parts.GetCount()):
    got = None
    used = None
    for g in getters:
        if hasattr(parts, g):
            try:
                got = getattr(parts, g)(i)
                if got is not None:
                    used = g
                    break
            except Exception:
                pass
    if got is None:
        try:
            got = parts[i]
            used = "__getitem__"
        except Exception:
            pass
    pr("COMPONENT_INDEX", i, "GETTER", used, "OBJ", got)
    if got is not None:
        components.append(got)
        name = trycall(f"comp[{i}].GetName", got.GetName if hasattr(got,"GetName") else lambda:None)
        pr("COMP_METHODS", i, name, [n for n in dir(got) if not n.startswith("_")])
        # Probe default axes/planes on inserted component.
        for cname in ["o3d_axisOX","o3d_axisOY","o3d_axisOZ","o3d_planeXOY","o3d_planeXOZ","o3d_planeYOZ"]:
            if hasattr(c3d, cname) and hasattr(got, "GetDefaultObject"):
                val = getattr(c3d, cname)
                obj = trycall(f"{name}.GetDefaultObject({cname}={val})", lambda got=got,val=val: got.GetDefaultObject(val))
                if obj is not None:
                    try:
                        pr("DEFAULT_OBJECT", name, cname, obj.GetName(), obj.GetModelObjectType())
                    except Exception:
                        pr("DEFAULT_OBJECT", name, cname, obj)

mates = d3.GetMateConstraints()
pr("MATES_CLASS", type(mates), type(mates).__name__)
pr("MATES_METHODS", [n for n in dir(mates) if not n.startswith("_")])
try:
    pr("MATES_COUNT_INITIAL", mates.GetCount())
except Exception as e:
    pr("MATES_COUNT_ERR", repr(e))

# Probe creation of native transmission object on the throwaway copy.
tr = trycall("mates.Add(mc_Transmission)", lambda: mates.Add(c3d.mc_Transmission))
if tr is not None:
    pr("TRANSMISSION_RAW_TYPE", type(tr), type(tr).__name__)
    tr2 = trycall("cast IMate3DTransmission", lambda: ksapi.IMate3DTransmission(tr))
    if tr2 is None:
        try:
            tr2 = ksapi.IMate3DTransmission(tr.reference, app)
            pr("OK cast IMate3DTransmission(reference)", tr2)
        except Exception as e:
            pr("ERR cast reference", repr(e))
    if tr2 is not None:
        pr("TRANSMISSION_METHODS", [n for n in dir(tr2) if not n.startswith("_")])
        for mt in [getattr(c3d,"ksMMotionUnknown",0), getattr(c3d,"ksMMotionLinear",1), getattr(c3d,"ksMMotionRotation",2)]:
            trycall(f"SetMotionType1({mt})", lambda mt=mt: tr2.SetMotionType1(mt))
            trycall("GetMotionType1", tr2.GetMotionType1)
        trycall("SetScale(25,18)", lambda: tr2.SetScale(25.0,18.0))
        trycall("GetScale1", tr2.GetScale1)
        trycall("GetScale2", tr2.GetScale2)
        trycall("SetDirection1(True)", lambda: tr2.SetDirection1(True))
        trycall("SetDirection2(False)", lambda: tr2.SetDirection2(False))
        trycall("GetDirection1", tr2.GetDirection1)
        trycall("GetDirection2", tr2.GetDirection2)
        trycall("Transmission.Update without bases", tr2.Update)

# Enumerate mate constants and motion constants.
for name in sorted(dir(c3d)):
    if name.startswith("mc_") or name.startswith("ksMMotion"):
        try:
            pr("CONST", name, getattr(c3d,name))
        except Exception:
            pass

# Inspect related classes/source.
for clsname in ["IParts7","IPart7","IMateConstraints3D","IMateConstraint3D","IMate3DTransmission","IComponentPositioner"]:
    cls = getattr(ksapi, clsname, None)
    pr("CLASS", clsname, cls)
    if cls is not None:
        pr("CLASS_METHODS", clsname, [n for n in dir(cls) if not n.startswith("_")])
        try:
            pr("CLASS_SOURCE", clsname, inspect.getsource(cls)[:30000])
        except Exception as e:
            pr("CLASS_SOURCE_ERR", clsname, repr(e))

# Close without saving: this was a destructive capability probe only.
try:
    doc.Close(c.kdDoNotSaveChanges)
except Exception as e:
    pr("CLOSE_ERR", repr(e))

pr("RESULT=7338048_ANIMATION_DEEP_PROBE_PASS")
