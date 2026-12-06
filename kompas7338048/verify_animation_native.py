from __future__ import annotations
import json, os, shutil, tempfile, time
from pathlib import Path
import ksapi
from constants import constants as c
from constants3d import constants as c3d
import native_lib as lib

ROOT=Path("animation7338048").resolve()
A3D="7338048_Механизм_Сборка_ANIMATION.a3d"

EXPECTED={
 "M01_rotation_rotation_stage1":(c3d.ksMMotionRotation,c3d.ksMMotionRotation,18.0,25.0),
 "M02_rotation_rotation_stage2":(c3d.ksMMotionRotation,c3d.ksMMotionRotation,59.0,27.0),
 "M03_rotation_linear_rack":(c3d.ksMMotionRotation,c3d.ksMMotionLinear,1.0,50.0),
}

def req(v,msg):
    if v is None or (isinstance(v,bool) and not v): raise RuntimeError(msg)
    return v

def app_get():
    for _ in range(60):
        try:a=ksapi.GetKompas()
        except Exception:a=None
        if a is not None:return a
        time.sleep(1)
    raise RuntimeError("api")

def inspect_doc(app,path):
    doc=req(app.GetDocuments().Open(str(path),True,False),f"open {path}")
    d3=req(ksapi.IKompasDocument3D(doc),"d3")
    top=req(d3.GetTopPart(),"top")
    req(top.GetParts().GetCount()==10,"component count")
    req(top.RebuildModel(True),"rebuild")
    mates=req(d3.GetMateConstraints(),"mates")
    print("VERIFY_MATES",mates.GetCount(),flush=True)
    req(mates.GetCount()>=16,"mate count")
    found={}
    for i in range(mates.GetCount()):
        m=req(mates.GetMateConstraint3D(i),f"mate {i}")
        name=m.GetName()
        typ=m.GetConstraintType()
        print("VERIFY_MATE",i,name,typ,flush=True)
        if name in EXPECTED:
            req(typ==c3d.mc_Transmission,f"{name} not transmission")
            t=req(ksapi.IMate3DTransmission(m),f"cast {name}")
            vals=(t.GetMotionType1(),t.GetMotionType2(),t.GetScale1(),t.GetScale2())
            print("VERIFY_TRANS",name,vals,t.GetDirection1(),t.GetDirection2(),flush=True)
            e=EXPECTED[name]
            req(vals[0]==e[0] and vals[1]==e[1],f"{name} motion")
            req(abs(vals[2]-e[2])<1e-9 and abs(vals[3]-e[3])<1e-9,f"{name} scale")
            req(t.GetBaseObject1() is not None and t.GetBaseObject2() is not None,f"{name} base")
            if e[0]==c3d.ksMMotionRotation: req(t.GetRotationAxis1() is not None,f"{name} axis1")
            if e[1]==c3d.ksMMotionRotation: req(t.GetRotationAxis2() is not None,f"{name} axis2")
            if e[1]==c3d.ksMMotionLinear: req(t.GetTrajectory2() is not None,f"{name} trajectory2")
            found[name]=True
    req(set(found)==set(EXPECTED),f"missing transmissions {set(EXPECTED)-set(found)}")
    doc.Close(c.kdDoNotSaveChanges)
    return mates.GetCount()

def main():
    app=app_get()
    path=ROOT/A3D
    lib.native_gate(path)
    n=inspect_doc(app,path)

    # Portability: move complete animation directory away from source, hide both original CAD dirs.
    portable=Path("animation7338048_portable").resolve()
    if portable.exists(): shutil.rmtree(portable)
    shutil.copytree(ROOT,portable)
    src_hidden=Path("native7338048__hidden").resolve()
    anim_hidden=Path("animation7338048__hidden").resolve()
    src=Path("native7338048").resolve()
    try:
        if src_hidden.exists(): shutil.rmtree(src_hidden)
        if anim_hidden.exists(): shutil.rmtree(anim_hidden)
        src.rename(src_hidden)
        ROOT.rename(anim_hidden)
        pn=inspect_doc(app,portable/A3D)
        print("PORTABLE_ANIMATION_OK",pn,flush=True)
    finally:
        if not ROOT.exists() and anim_hidden.exists(): anim_hidden.rename(ROOT)
        if not src.exists() and src_hidden.exists(): src_hidden.rename(src)
    print("RESULT=7338048_ANIMATION_NATIVE_VERIFY_PASS",flush=True)

if __name__=="__main__":
    main()
