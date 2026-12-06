from __future__ import annotations
import math
import os
import shutil
import time
from pathlib import Path

import ksapi
from constants import constants as c
from constants3d import constants as c3d
import native_lib as lib

SRC = Path("native7338048").resolve()
OUT = Path("animation7338048").resolve()
A3D_NAME = "7338048_Механизм_Сборка_ANIMATION.a3d"

LABELS = {
    "7338048_Вал_1_ведущий.m3d": "1 Ведущий вал",
    "7338048_Шестерня_2_z25_m4.m3d": "2 Шестерня первой ступени",
    "7338048_Колесо_3_z59_m2.m3d": "3 Колесо второй ступени",
    "7338048_Колесо_4_z18_m4.m3d": "4 Колесо первой ступени",
    "7338048_Вал_5_ведомый.m3d": "5 Ведомый вал",
    "7338048_Рейка_6_m4.m3d": "6 Рейка",
    "7338048_Направляющая_7.m3d": "7 Направляющая",
    "7338048_Водило_8.m3d": "8 Водило",
    "7338048_Опора_9.m3d": "9 Шарнирная опора",
    "7338048_Шестерня_10_z27_m2.m3d": "10 Шестерня второй ступени",
}

def req(v, msg):
    if v is None or (isinstance(v, bool) and not v):
        raise RuntimeError(msg)
    return v

def get_app():
    for _ in range(60):
        try:
            a = ksapi.GetKompas()
        except Exception:
            a = None
        if a is not None:
            return a
        time.sleep(1)
    raise RuntimeError("KOMPAS API unavailable")

def copy_clean():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    for name in LABELS:
        shutil.copy2(SRC / name, OUT / name)
    shutil.copy2(SRC / "7338048_Механизм_Сборка.a3d", OUT / A3D_NAME)

def basename(part):
    try:
        return Path(part.GetFileName()).name
    except Exception:
        return ""

def parts_map(top):
    ps=req(top.GetParts(),"parts")
    out={}
    for i in range(ps.GetCount()):
        q=req(ps.GetPart(i), f"part {i}")
        fn=basename(q)
        print("COMP", i, fn, q.GetName(), flush=True)
        if fn in LABELS:
            q.SetName(LABELS[fn])
            out[fn]=q
    missing=sorted(set(LABELS)-set(out))
    req(not missing, f"missing parts: {missing}")
    req(len(out)==10, f"expected 10 mapped parts, got {len(out)}")
    return out

def obj(part, typ):
    return req(part.GetDefaultObject(typ), f"default object {part.GetName()} {typ}")

def add_mate(mates, typ, o1, o2, name, param=None):
    m=req(mates.Add(typ), f"add mate {name}")
    m.SetName(name)
    m.SetBaseObject1(o1)
    m.SetBaseObject2(o2)
    if param is not None:
        m.SetParamValue(float(param))
    req(m.Update(), f"update mate {name}")
    print("MATE_OK", name, "type", m.GetConstraintType(), "param", m.GetParamValue(), flush=True)
    return m

def add_transmission(mates, p1, p2, name, motion1, motion2, scale1, scale2,
                     axis1=None, axis2=None, trajectory1=None, trajectory2=None,
                     dir1=True, dir2=False):
    base=req(mates.Add(c3d.mc_Transmission), f"add transmission {name}")
    t=req(ksapi.IMate3DTransmission(base), f"cast transmission {name}")
    t.SetName(name)
    t.SetBaseObject1(p1)
    t.SetBaseObject2(p2)
    t.SetMotionType1(motion1)
    t.SetMotionType2(motion2)
    if axis1 is not None: t.SetRotationAxis1(axis1)
    if axis2 is not None: t.SetRotationAxis2(axis2)
    if trajectory1 is not None: t.SetTrajectory1(trajectory1)
    if trajectory2 is not None: t.SetTrajectory2(trajectory2)
    t.SetDirection1(bool(dir1)); t.SetDirection2(bool(dir2))
    req(t.SetScale(float(scale1), float(scale2)), f"scale {name}")
    req(t.Update(), f"update transmission {name}")
    print("TRANS_OK", name,
          "motion",t.GetMotionType1(),t.GetMotionType2(),
          "scale",t.GetScale1(),t.GetScale2(),
          "dir",t.GetDirection1(),t.GetDirection2(),
          flush=True)
    return t

def placement_matrix(part):
    pl=req(part.GetPlacement(), "placement")
    errors=[]
    try:
        v=pl.GetMatrix3D()
        if v is not None:
            a=tuple(round(float(x),12) for x in v)
            if len(a)==16:
                return a
    except Exception as e:
        errors.append(("GetMatrix3D",repr(e)))
    try:
        # In KsAPI GetSummMatrix is called on the containing part and takes
        # the component as an argument. For inserted components the local
        # placement matrix above is preferred; this fallback is diagnostic.
        v=part.GetSummMatrix(part)
        if v is not None:
            a=tuple(round(float(x),12) for x in v)
            if len(a)==16:
                return a
    except Exception as e:
        errors.append(("GetSummMatrix",repr(e)))
    print("PLACEMENT_MATRIX_ERROR",part.GetFileName(),errors,flush=True)
    return None

def matrix_z_candidates(m):
    if not m or len(m)!=16:
        return None
    # KOMPAS SDK documents a 4x4 row-serialized matrix. We log both common
    # orientation conventions; the delta itself is used only after the matrix
    # has proved to be readable.
    return (
        math.degrees(math.atan2(m[4],m[0])),
        math.degrees(math.atan2(m[1],m[0])),
    )

def matrix_translation_candidates(m):
    if not m or len(m)!=16:
        return None
    return ((m[3],m[7],m[11]),(m[12],m[13],m[14]))

def move_test(d3, parts):
    pos=req(d3.GetComponentPositioner(),"positioner")
    gear=parts["7338048_Шестерня_2_z25_m4.m3d"]
    shaft=parts["7338048_Вал_1_ведущий.m3d"]
    wheel4=parts["7338048_Колесо_4_z18_m4.m3d"]
    pin10=parts["7338048_Шестерня_10_z27_m2.m3d"]
    wheel3=parts["7338048_Колесо_3_z59_m2.m3d"]
    carrier=parts["7338048_Водило_8.m3d"]
    rack=parts["7338048_Рейка_6_m4.m3d"]

    tracked={"gear2":gear,"wheel4":wheel4,"pin10":pin10,"wheel3":wheel3,"carrier":carrier,"rack":rack}
    before={k:placement_matrix(v) for k,v in tracked.items()}
    for k,m in before.items():
        print("MOVE_BEFORE_MATRIX",k,m,"Z",matrix_z_candidates(m),"T",matrix_translation_candidates(m),flush=True)
    req(all(m is not None for m in before.values()),"cannot read component placement matrices")

    req(pos.InitAxis(obj(shaft,c3d.o3d_axisOZ)), "positioner axis")
    # Official SDK Positioner_Type: pnRotate = 1.
    prep=pos.Prepare(gear, getattr(c3d,"pnRotate",1))
    print("POSITIONER_PREPARE",prep,flush=True)
    # API docs: angle in radians.
    rot=pos.RotateComponent(math.radians(10.0))
    print("POSITIONER_ROTATE",rot,flush=True)
    fin=pos.Finish()
    print("POSITIONER_FINISH",fin,flush=True)
    try: d3.RebuildDocument()
    except Exception: pass

    after={k:placement_matrix(v) for k,v in tracked.items()}
    changed_names=[]
    for k,m in after.items():
        print("MOVE_AFTER_MATRIX",k,m,"Z",matrix_z_candidates(m),"T",matrix_translation_candidates(m),flush=True)
        if before[k] != m:
            changed_names.append(k)
    print("MOVE_CHANGED",changed_names,flush=True)
    req("gear2" in changed_names, f"leading gear did not change: {changed_names}")
    req(len(changed_names)>=2, f"movement did not propagate, changed={changed_names}")
    req(any(k in changed_names for k in ("wheel4","pin10","wheel3","carrier","rack")),
        f"no dependent component changed: {changed_names}")
    print("MOVE_PROPAGATION_OK",changed_names,flush=True)

def main():
    copy_clean()
    app=get_app()
    docs=req(app.GetDocuments(),"Documents")
    path=OUT/A3D_NAME
    doc=req(docs.Open(str(path), True, False),"open animation copy")
    d3=req(ksapi.IKompasDocument3D(doc),"d3")
    top=req(d3.GetTopPart(),"top")
    parts=parts_map(top)
    mates=req(d3.GetMateConstraints(),"mates")
    req(mates.GetCount()==0, f"expected clean mate collection, got {mates.GetCount()}")

    p1=parts["7338048_Вал_1_ведущий.m3d"]
    g2=parts["7338048_Шестерня_2_z25_m4.m3d"]
    w3=parts["7338048_Колесо_3_z59_m2.m3d"]
    w4=parts["7338048_Колесо_4_z18_m4.m3d"]
    p5=parts["7338048_Вал_5_ведомый.m3d"]
    rack=parts["7338048_Рейка_6_m4.m3d"]
    guide=parts["7338048_Направляющая_7.m3d"]
    carrier=parts["7338048_Водило_8.m3d"]
    pin10=parts["7338048_Шестерня_10_z27_m2.m3d"]

    # Leave each rotating gear one rotational DOF about a fixed shaft.
    add_mate(mates,c3d.mc_Concentric,obj(g2,c3d.o3d_axisOZ),obj(p1,c3d.o3d_axisOZ),"P01_concentric_gear2_shaft1")
    add_mate(mates,c3d.mc_Distance,obj(g2,c3d.o3d_planeXOY),obj(p1,c3d.o3d_planeXOY),"P02_axial_gear2_shaft1",5.0)
    add_mate(mates,c3d.mc_Concentric,obj(w4,c3d.o3d_axisOZ),obj(p5,c3d.o3d_axisOZ),"P03_concentric_wheel4_shaft5")
    add_mate(mates,c3d.mc_Distance,obj(w4,c3d.o3d_planeXOY),obj(p5,c3d.o3d_planeXOY),"P04_axial_wheel4_shaft5",5.0)
    add_mate(mates,c3d.mc_Concentric,obj(pin10,c3d.o3d_axisOZ),obj(p5,c3d.o3d_axisOZ),"P05_concentric_pinion10_shaft5")
    add_mate(mates,c3d.mc_Distance,obj(pin10,c3d.o3d_planeXOY),obj(p5,c3d.o3d_planeXOY),"P06_axial_pinion10_shaft5",35.0)
    add_mate(mates,c3d.mc_Concentric,obj(w3,c3d.o3d_axisOZ),obj(p1,c3d.o3d_axisOZ),"P07_concentric_wheel3_shaft1")
    add_mate(mates,c3d.mc_Distance,obj(w3,c3d.o3d_planeXOY),obj(p1,c3d.o3d_planeXOY),"P08_axial_wheel3_shaft1",35.0)

    # Rigid groups required by the mechanism.
    add_mate(mates,c3d.mc_Dependent,pin10,w4,"P09_dependent_pinion10_wheel4")
    add_mate(mates,c3d.mc_Dependent,carrier,w3,"P10_dependent_carrier_wheel3")
    add_mate(mates,c3d.mc_Dependent,guide,carrier,"P11_dependent_guide_carrier")

    # Rack/guide: two coincident coordinate planes preserve orientation and leave translation along X.
    add_mate(mates,c3d.mc_Coincidence,obj(rack,c3d.o3d_planeXOY),obj(guide,c3d.o3d_planeXOY),"P12_rack_guide_XY")
    add_mate(mates,c3d.mc_Coincidence,obj(rack,c3d.o3d_planeXOZ),obj(guide,c3d.o3d_planeXOZ),"P13_rack_guide_XZ")

    # Official KOMPAS ratio field = revolutions of component 1 : revolutions of component 2.
    # gear2 -> wheel4: 1 turn of z25 drives z18 by 25/18 turns => ratio 18:25.
    add_transmission(mates,g2,w4,"M01_rotation_rotation_stage1",
        c3d.ksMMotionRotation,c3d.ksMMotionRotation,18.0,25.0,
        axis1=obj(g2,c3d.o3d_axisOZ),axis2=obj(w4,c3d.o3d_axisOZ),dir1=True,dir2=False)

    # pinion10 -> wheel3: 1 turn of z27 drives z59 by 27/59 => ratio 59:27.
    add_transmission(mates,pin10,w3,"M02_rotation_rotation_stage2",
        c3d.ksMMotionRotation,c3d.ksMMotionRotation,59.0,27.0,
        axis1=obj(pin10,c3d.o3d_axisOZ),axis2=obj(w3,c3d.o3d_axisOZ),dir1=True,dir2=False)

    # Rotation -> translation official ratio for rack-pinion is 1:R, R=50 mm.
    add_transmission(mates,g2,rack,"M03_rotation_linear_rack",
        c3d.ksMMotionRotation,c3d.ksMMotionLinear,1.0,50.0,
        axis1=obj(g2,c3d.o3d_axisOZ),trajectory2=obj(guide,c3d.o3d_axisOX),dir1=True,dir2=True)

    req(top.RebuildModel(True),"rebuild with mates")
    print("MATE_COUNT",mates.GetCount(),flush=True)
    req(mates.GetCount()>=16, f"mate count too small: {mates.GetCount()}")
    req(doc.Save(),"save animation a3d")
    lib.native_gate(path)
    doc.Close(c.kdDoNotSaveChanges)

    # Reopen and prove persistence before movement test.
    doc=req(docs.Open(str(path), True, False),"reopen animation")
    d3=req(ksapi.IKompasDocument3D(doc),"reopen d3")
    top=req(d3.GetTopPart(),"reopen top")
    parts=parts_map(top)
    mates=req(d3.GetMateConstraints(),"reopen mates")
    print("REOPEN_MATE_COUNT",mates.GetCount(),flush=True)
    req(mates.GetCount()>=16,"mates not persisted")
    req(top.RebuildModel(True),"reopen rebuild")

    # Move only the leading gear and require propagation via native mates.
    move_test(d3,parts)
    doc.Close(c.kdDoNotSaveChanges)

    print("RESULT=7338048_ANIMATION_NATIVE_BUILD_PASS",flush=True)

if __name__=="__main__":
    main()
