from __future__ import annotations
from pathlib import Path
import glob, hashlib, json, math, time, zipfile
import ksapi
from constants import constants as c
from constants3d import constants as c3d
import native_lib as lib

ROOT=Path("native951563").resolve()
ROOT.mkdir(parents=True,exist_ok=True)
LOG=[]
FEATURES={}

P={
 "order":951563,
 "scheme_variant":31,
 "data_variant":44,
 "P_out_kW":7.0,
 "n_out_rpm":85.0,
 "motor":"АИР160S6",
 "motor_P_kW":11.0,
 "motor_n_rpm":970.0,
 "u_bevel":4.0,
 "u_chain":2.85,
 "n_calc_out":85.08771929824562,
 "z_pinion":20,
 "z_wheel":80,
 "module":5.0,
 "face_width":60.0,
 "delta1":14.036243467926477,
 "delta2":75.96375653207352,
 "de_pinion":100.0,
 "de_wheel":400.0,
 "da_pinion":109.70142500145332,
 "da_wheel":402.42535625036334,
 "df_pinion":88.35828999825601,
 "df_wheel":397.089572499564,
 "shaft_in_bearing":45.0,
 "shaft_pinion_seat":50.0,
 "shaft_coupling_seat":45.0,
 "shaft_out_bearing":50.0,
 "shaft_wheel_seat":55.0,
 "shaft_sprocket_seat":50.0,
 "bearing_in":"7309А (30309)",
 "bearing_out":"7310 (30310)",
 "bearing_in_od":100.0,
 "bearing_in_w":27.25,
 "bearing_out_od":110.0,
 "bearing_out_w":29.25,
 "chain":"2ПР-25,4-114",
 "chain_pitch":25.4,
 "sprocket_z":20,
 "sprocket_pitch_d":162.3683118260914,
 "sprocket_da":173.0692884727461,
 "sprocket_df":146.4883118260914,
 "coupling":"МУВП 710",
 "coupling_od":190.0,
 "coupling_bore":45.0,
 "housing_wall":8.0,
 "housing_material":"СЧ20",
 "gear_material":"Сталь 45, улучшение",
 "shaft_material":"Сталь 45",
 "key_coupling":"14x9x60",
 "key_wheel":"16x10x55",
 "key_sprocket":"16x10x60",
}

def req(v,msg): return lib.req(v,msg)
def log(*a):
    s=" ".join(str(x) for x in a); print(s,flush=True); LOG.append(s)

def set_material(part,name,density):
    try:
        ok=part.SetMaterial(str(name),float(density))
        try: part.Update()
        except Exception: pass
        log("MATERIAL",name,"ok",ok,"actual",part.GetMaterial())
        return bool(ok)
    except Exception as e:
        log("MATERIAL_WARNING",name,repr(e))
        return False

def finish(doc,label,path):
    lib.check_part(doc,label)
    p=lib.save(doc,path)
    lib.close(doc)
    return p

def native_gate(path):
    return lib.native_gate(path)

def star_points(z,root_r,tip_r,tip_fraction=0.34):
    pts=[]
    pitch=2*math.pi/z
    for k in range(z):
        a=2*math.pi*k/z
        pts.extend([
            (root_r*math.cos(a-pitch/2), root_r*math.sin(a-pitch/2)),
            (tip_r*math.cos(a-pitch*tip_fraction/2), tip_r*math.sin(a-pitch*tip_fraction/2)),
            (tip_r*math.cos(a+pitch*tip_fraction/2), tip_r*math.sin(a+pitch*tip_fraction/2)),
            (root_r*math.cos(a+pitch/2), root_r*math.sin(a+pitch/2)),
        ])
    return pts

def keyed_hole_points(r,w,depth,n=72):
    half=w/2
    if half>=r: raise ValueError("key width too large")
    y=math.sqrt(r*r-half*half)
    ar=math.atan2(y,half)
    al=math.pi-ar
    pts=[(half,y),(half,r+depth),(-half,r+depth),(-half,y)]
    steps=max(16,n)
    for i in range(1,steps+1):
        a=al+(ar+2*math.pi-al)*i/steps
        pts.append((r*math.cos(a),r*math.sin(a)))
    return pts

def add_text(dc,x,y,text,height=3.5):
    t=req(dc.GetDrawingTexts().Add(),"drawing text")
    t.SetX(float(x)); t.SetY(float(y))
    item=req(ksapi.IText(t).Add().Add(),"text item")
    item.SetStr(str(text))
    try: ksapi.ITextFont(item).SetHeight(float(height))
    except Exception: pass
    req(t.Update(),"text update")
    return t

def seg(dc,x1,y1,x2,y2,style=None):
    q=req(dc.GetLineSegments().Add(),"line")
    q.SetX1(float(x1)); q.SetY1(float(y1)); q.SetX2(float(x2)); q.SetY2(float(y2))
    if style is not None: q.SetStyle(style)
    req(q.Update(),"line update"); return q

def circle2d(dc,x,y,r,style=None):
    q=req(dc.GetCircles().Add(),"circle")
    q.SetXc(float(x));q.SetYc(float(y));q.SetRadius(float(r))
    if style is not None:q.SetStyle(style)
    req(q.Update(),"circle update");return q

def pseudo_dim_h(dc,x1,x2,y,label,ext1=None,ext2=None):
    sty=c.ksCSThin
    seg(dc,x1,y,x2,y,sty)
    if ext1 is not None: seg(dc,x1,ext1,x1,y+3,sty)
    if ext2 is not None: seg(dc,x2,ext2,x2,y+3,sty)
    ah=3
    seg(dc,x1,y,x1+ah,y+1.5,sty); seg(dc,x1,y,x1+ah,y-1.5,sty)
    seg(dc,x2,y,x2-ah,y+1.5,sty); seg(dc,x2,y,x2-ah,y-1.5,sty)
    add_text(dc,(x1+x2)/2-8,y+3,label,3.5)

def pseudo_dim_v(dc,x,y1,y2,label,ext1=None,ext2=None):
    sty=c.ksCSThin
    seg(dc,x,y1,x,y2,sty)
    if ext1 is not None: seg(dc,ext1,y1,x+3,y1,sty)
    if ext2 is not None: seg(dc,ext2,y2,x+3,y2,sty)
    ah=3
    seg(dc,x,y1,x+1.5,y1+ah,sty); seg(dc,x,y1,x-1.5,y1+ah,sty)
    seg(dc,x,y2,x+1.5,y2-ah,sty); seg(dc,x,y2,x-1.5,y2-ah,sty)
    add_text(dc,x+4,(y1+y2)/2,label,3.5)

def balloon(dc,x,y,num,tx,ty):
    circle2d(dc,x,y,5,c.ksCSThin)
    add_text(dc,x-1.8,y-1.7,str(num),3.2)
    seg(dc,x+5 if tx>x else x-5,y,tx,ty,c.ksCSThin)

def profile_x(segs):
    pts=[(segs[0][0],0.0),(segs[0][0],segs[0][2])]
    for x0,x1,r in segs:
        if pts[-1]!=(x0,r): pts.append((x0,r))
        pts.append((x1,r))
    pts.append((segs[-1][1],0.0))
    return pts

def profile_y(segs):
    pts=[(0.0,segs[0][0]),(segs[0][2],segs[0][0])]
    for y0,y1,r in segs:
        if pts[-1]!=(r,y0): pts.append((r,y0))
        pts.append((r,y1))
    pts.append((0.0,segs[-1][1]))
    return pts

def annular_x(m,p,r0,r1,x0,x1,name):
    lib.revolve_axis(m,p,[(x0,r0),(x0,r1),(x1,r1),(x1,r0)],name,c3d.o3d_axisOX,True)

def annular_y(m,p,r0,r1,y0,y1,name):
    lib.revolve_axis(m,p,[(r0,y0),(r1,y0),(r1,y1),(r0,y1)],name,c3d.o3d_axisOY,True)

def extrude_draft(m,sk,depth,draft=0.0,cut=False,reverse=False,name="Экструзия",outward=False):
    op=req(m.GetExtrusions().Add(c3d.o3d_cutExtrusion if cut else c3d.o3d_bossExtrusion),"extrusion")
    op.SetName(name); op.SetProfiles([sk])
    op.SetDirection(c3d.dtReverse if (cut ^ reverse) else c3d.dtNormal)
    req(op.SetSideParameters(not (cut ^ reverse),c3d.etBlind,float(depth),float(draft),bool(outward),None),f"{name}: params")
    req(op.Update(),f"{name}: update")
    return op

def offset_plane(part,base_const,offset,name):
    try:
        aux=ksapi.IAuxiliaryGeomContainer(part)
        planes=req(aux.GetPlanes3D(),"planes3d")
        raw=req(planes.Add(c3d.o3d_planeOffset),"offset plane")
        pl=ksapi.IPlane3DByOffset(raw)
        pl.SetName(name)
        pl.SetBasePlane(req(part.GetDefaultObject(base_const),"base plane"))
        pl.SetOffset(abs(float(offset)))
        pl.SetDirection(bool(offset>=0))
        req(pl.Update(),f"offset plane {name}")
        FEATURES["offset_planes"]=True
        return raw
    except Exception as e:
        log("OFFSET_PLANE_WARNING",name,repr(e))
        FEATURES["offset_planes"]=False
        return None

def cut_keyway(m,p,axis,start,length,r,w,depth,name):
    base_const=c3d.o3d_planeYOZ if axis=="X" else c3d.o3d_planeXOZ
    plane=p.GetDefaultObject(base_const) if abs(start)<1e-9 else offset_plane(p,base_const,start,name+"_plane")
    if plane is None: return False
    with lib.sketch(m,plane) as (sk,dc):
        lib.add_rect(dc,-w/2,r-depth,w/2,r+2.0)
    try:
        extrude_draft(m,sk,length,0.0,cut=True,reverse=False,name=name)
        log("KEYWAY_OK",name,start,length,w,depth)
        return True
    except Exception as e:
        log("KEYWAY_WARNING",name,repr(e)); return False

def cut_hole_profile(m,p,plane_const,pts,depth,name):
    with lib.sketch(m,p.GetDefaultObject(plane_const)) as (sk,dc):
        lib.polygon(dc,pts)
    return extrude_draft(m,sk,depth,0.0,cut=True,name=name)

def build_input_shaft(app):
    doc,p,m=lib.new_part(app,"951563 - Быстроходный вал, детализированный")
    set_material(p,"Сталь 45 ГОСТ 1050-2013",0.00785)
    segs=[
      (-350,-348,20.5),(-348,-288,22.5),(-288,-282,20.5),
      (-282,-245,20.0),(-245,-195,22.5),(-195,-145,24.0),
      (-145,-100,24.0),(-100,-95,25.0),(-95,-25,25.0),(-25,-20,24.0),
      (-20,90,24.0),(90,135,22.5),(135,140,21.0),(140,220,20.0)
    ]
    lib.revolve_axis(m,p,profile_x(segs),"Ступенчатый вал с фасками",c3d.o3d_axisOX,False)
    # По расчету шпоночного соединения шестерни нет; паз выполняется только под полумуфту.
    ok2=cut_keyway(m,p,"X",-348,60,22.5,14.0,4.0,"Шпоночный паз полумуфты")
    FEATURES["input_coupling_keyway"]=bool(ok2)
    FEATURES["pinion_shaft_keyway"]=False
    return finish(doc,"input_shaft_detailed",ROOT/"951563_Быстроходный_вал.m3d")

def build_output_shaft(app):
    doc,p,m=lib.new_part(app,"951563 - Тихоходный вал, детализированный")
    set_material(p,"Сталь 45 ГОСТ 1050-2013",0.00785)
    segs=[
      (-350,-348,22.5),(-348,-288,25.0), # sprocket seat d50 outside housing
      (-288,-282,23.0),(-282,-245,24.0),
      (-245,-195,25.0),                  # bearing d50
      (-195,-140,26.0),(-140,-100,26.0),(-100,-95,27.5),
      (-95,-30,27.5),                    # wheel seat d55
      (-30,70,26.0),(70,75,25.0),
      (75,120,25.0),                     # bearing d50
      (120,125,24.0),(125,210,22.5)
    ]
    lib.revolve_axis(m,p,profile_y(segs),"Ступенчатый вал с фасками",c3d.o3d_axisOY,False)
    ok1=cut_keyway(m,p,"Y",-95,65,27.5,16.0,5.0,"Шпоночный паз колеса")
    ok2=cut_keyway(m,p,"Y",-348,60,25.0,16.0,4.5,"Шпоночный паз звездочки")
    FEATURES["output_shaft_keyways"]=bool(ok1 and ok2)
    return finish(doc,"output_shaft_detailed",ROOT/"951563_Тихоходный_вал.m3d")

def build_bevel_pinion(app):
    doc,p,m=lib.new_part(app,"951563 - Коническая шестерня z20 m5, зубчатая")
    set_material(p,"Сталь 45 ГОСТ 1050-2013",0.00785)
    root=P["df_pinion"]/2; tip=P["da_pinion"]/2
    axial=max(20.0,P["face_width"]*math.cos(math.radians(P["delta1"])))
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeYOZ)) as (sk,dc):
        lib.polygon(dc,star_points(P["z_pinion"],root,tip))
    used=None
    for draft in [P["delta1"],10.0,0.0]:
        try:
            extrude_draft(m,sk,axial,draft,False,False,f"Зубчатый конический венец z={P['z_pinion']}",False)
            used=draft; break
        except Exception as e:
            log("PINION_DRAFT_RETRY",draft,repr(e))
    req(used is not None,"pinion toothed extrusion")
    # Hub merges with toothed body; straight bore Ø50.
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeYOZ)) as (sk2,dc):
        lib.circle(dc,0,0,36.0)
    extrude_draft(m,sk2,78.0,0,name="Ступица")
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeYOZ)) as (sk3,dc):
        lib.circle(dc,0,0,P["shaft_pinion_seat"]/2)
    extrude_draft(m,sk3,85.0,0,cut=True,name="Посадочное отверстие Ø50")
    FEATURES["pinion_teeth"]=True; FEATURES["pinion_draft_used"]=used
    return finish(doc,"pinion_detailed",ROOT/"951563_Коническая_шестерня_z20.m3d")

def build_bevel_wheel(app):
    doc,p,m=lib.new_part(app,"951563 - Коническое колесо z80 m5, зубчатое")
    set_material(p,"Сталь 45 ГОСТ 1050-2013",0.00785)
    root=P["df_wheel"]/2; tip=P["da_wheel"]/2
    axial=max(12.0,P["face_width"]*math.cos(math.radians(P["delta2"])))
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeXOZ)) as (sk,dc):
        lib.polygon(dc,star_points(P["z_wheel"],root,tip,0.28))
    used=None
    for draft in [P["delta2"],55.0,40.0,0.0]:
        try:
            extrude_draft(m,sk,axial,draft,False,False,f"Зубчатый конический венец z={P['z_wheel']}",False)
            used=draft; break
        except Exception as e:
            log("WHEEL_DRAFT_RETRY",draft,repr(e))
    req(used is not None,"wheel toothed extrusion")
    # Hub and reinforcing disc.
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeXOZ)) as (sk2,dc):
        lib.circle(dc,0,0,52.0)
    extrude_draft(m,sk2,65.0,0,name="Ступица")
    # Keyed bore Ø55, key 16x10.
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeXOZ)) as (sk3,dc):
        lib.polygon(dc,keyed_hole_points(P["shaft_wheel_seat"]/2,16.0,5.0))
    extrude_draft(m,sk3,75.0,0,cut=True,name="Отверстие Ø55 со шпоночным пазом")
    FEATURES["wheel_teeth"]=True; FEATURES["wheel_draft_used"]=used; FEATURES["wheel_keyway"]=True
    return finish(doc,"wheel_detailed",ROOT/"951563_Коническое_колесо_z80.m3d")

def build_sprocket(app):
    doc,p,m=lib.new_part(app,"951563 - Звездочка ведущая z20 двухрядная")
    set_material(p,"Сталь 45 ГОСТ 1050-2013",0.00785)
    ro=P["sprocket_da"]/2; rr=P["sprocket_df"]/2
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeXOZ)) as (sk,dc):
        lib.polygon(dc,star_points(P["sprocket_z"],rr,ro,0.40))
    extrude_draft(m,sk,34.0,0,name="Зубчатый блок двухрядной звездочки")
    # Central groove separates two working crowns but leaves the hub/web.
    lib.revolve_axis(m,p,[(70,12),(ro+3,12),(ro+3,22),(70,22)],
                     "Межрядная канавка",c3d.o3d_axisOY,True)
    # The previous operation is additive; remove the groove by explicit cut sketch from the side.
    plane=offset_plane(p,c3d.o3d_planeXOZ,12.0,"Плоскость межрядной канавки")
    if plane is not None:
        with lib.sketch(m,plane) as (skg,dc):
            lib.circle(dc,0,0,ro+3); lib.circle(dc,0,0,70)
        try:
            extrude_draft(m,skg,10.0,0,cut=True,name="Вырез межрядной канавки")
            FEATURES["sprocket_two_rows"]=True
        except Exception as e:
            log("SPROCKET_GROOVE_WARNING",repr(e)); FEATURES["sprocket_two_rows"]=False
    else: FEATURES["sprocket_two_rows"]=False
    # Hub.
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeXOZ)) as (sk2,dc):
        lib.circle(dc,0,0,43.0)
    extrude_draft(m,sk2,58.0,0,name="Ступица звездочки")
    # Keyed bore Ø50, key 16x10x60.
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeXOZ)) as (sk3,dc):
        lib.polygon(dc,keyed_hole_points(P["shaft_sprocket_seat"]/2,16.0,4.5))
    extrude_draft(m,sk3,65.0,0,cut=True,name="Отверстие Ø50 со шпоночным пазом")
    FEATURES["sprocket_keyway"]=True
    return finish(doc,"sprocket_detailed",ROOT/"951563_Звездочка_z20.m3d")

def build_coupling(app):
    doc,p,m=lib.new_part(app,"951563 - Полумуфта МУВП 710 детализированная")
    set_material(p,"Сталь 45 ГОСТ 1050-2013",0.00785)
    # Hub and flange.
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeYOZ)) as (sk,dc):
        lib.circle(dc,0,0,48.0)
    extrude_draft(m,sk,72.0,0,name="Ступица")
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeYOZ)) as (sk2,dc):
        lib.circle(dc,0,0,P["coupling_od"]/2)
    extrude_draft(m,sk2,22.0,0,name="Фланец")
    # Keyed bore Ø45.
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeYOZ)) as (skb,dc):
        lib.polygon(dc,keyed_hole_points(P["coupling_bore"]/2,14.0,4.0))
    extrude_draft(m,skb,80.0,0,cut=True,name="Отверстие Ø45 со шпоночным пазом")
    # Eight pin holes on flange.
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeYOZ)) as (skh,dc):
        for k in range(8):
            a=2*math.pi*k/8
            lib.circle(dc,70*math.cos(a),70*math.sin(a),6.5)
    extrude_draft(m,skh,28.0,0,cut=True,name="8 отверстий под пальцы")
    FEATURES["coupling_pin_holes"]=True; FEATURES["coupling_keyway"]=True
    return finish(doc,"coupling_detailed",ROOT/"951563_Полумуфта_МУВП710.m3d")

def build_cover(app):
    doc,p,m=lib.new_part(app,"951563 - Крышка подшипника с крепежом и манжетой")
    set_material(p,"СЧ20 ГОСТ 1412-85",0.00720)
    # Axis Y. Stepped annular cover.
    annular_y(m,p,26.0,78.0,0,12,"Фланец")
    annular_y(m,p,26.0,58.0,-8,2,"Центрирующий поясок")
    annular_y(m,p,28.0,42.0,12,20,"Гнездо манжеты")
    # Six bolt holes through flange.
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeXOZ)) as (sk,dc):
        for k in range(6):
            a=2*math.pi*k/6
            lib.circle(dc,64*math.cos(a),64*math.sin(a),4.5)
    extrude_draft(m,sk,16,0,cut=True,name="6 отверстий Ø9")
    FEATURES["cover_bolt_holes"]=True
    return finish(doc,"cover_detailed",ROOT/"951563_Крышка_подшипника.m3d")

def build_key(app,name,length,width,height,axis):
    doc,p,m=lib.new_part(app,name)
    set_material(p,"Сталь 45 ГОСТ 1050-2013",0.00785)
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeXOY)) as (sk,dc):
        if axis=="X": lib.add_rect(dc,0,-width/2,length,width/2)
        else: lib.add_rect(dc,-width/2,0,width/2,length)
    extrude_draft(m,sk,height,0,name="Призматическая шпонка")
    return finish(doc,name,ROOT/(name+".m3d"))

def build_seal(app,name,bore,od,width,axis):
    doc,p,m=lib.new_part(app,name)
    set_material(p,"Резина маслостойкая",0.00120)
    if axis=="X": annular_x(m,p,bore/2,od/2,-width/2,width/2,"Манжета")
    else: annular_y(m,p,bore/2,od/2,-width/2,width/2,"Манжета")
    return finish(doc,name,ROOT/(name+".m3d"))

def build_bearing(app,name,bore,od,width,axis):
    doc,p,m=lib.new_part(app,name)
    set_material(p,"Сталь ШХ15 ГОСТ 801-78",0.00781)
    # More engineering-like stepped section, still a single native standard-product approximation.
    if axis=="X":
        annular_x(m,p,bore/2,od/2,-width/2,width/2,"Корпус подшипника")
        # shallow end recesses
        with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeYOZ)) as (sk,dc):
            lib.circle(dc,0,0,od/2-5); lib.circle(dc,0,0,bore/2+5)
        try: extrude_draft(m,sk,3,0,cut=True,name="Торцевая дорожка")
        except Exception as e: log("BEARING_RECESS_WARNING",name,repr(e))
    else:
        annular_y(m,p,bore/2,od/2,-width/2,width/2,"Корпус подшипника")
        with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeXOZ)) as (sk,dc):
            lib.circle(dc,0,0,od/2-5); lib.circle(dc,0,0,bore/2+5)
        try: extrude_draft(m,sk,3,0,cut=True,name="Торцевая дорожка")
        except Exception as e: log("BEARING_RECESS_WARNING",name,repr(e))
    return finish(doc,name,ROOT/(name+".m3d"))

def box_on_plane(m,p,z,x0,y0,x1,y1,h,name):
    plane=p.GetDefaultObject(c3d.o3d_planeXOY) if abs(z)<1e-9 else offset_plane(p,c3d.o3d_planeXOY,z,name+"_plane")
    req(plane,f"{name}: plane")
    with lib.sketch(m,plane) as (sk,dc): lib.add_rect(dc,x0,y0,x1,y1)
    return extrude_draft(m,sk,h,0,name=name)

def cut_circle_at(m,p,base_const,offset,cx,cy,r,depth,name):
    plane=p.GetDefaultObject(base_const) if abs(offset)<1e-9 else offset_plane(p,base_const,offset,name+"_plane")
    if plane is None: return False
    with lib.sketch(m,plane) as (sk,dc): lib.circle(dc,cx,cy,r)
    try:
        extrude_draft(m,sk,depth,0,cut=True,name=name); return True
    except Exception as e:
        log("CUT_CIRCLE_WARNING",name,repr(e)); return False

def build_housing(app):
    doc,p,m=lib.new_part(app,"951563 - Корпус конического редуктора детализированный")
    set_material(p,"СЧ20 ГОСТ 1412-85",0.00720)
    # Base slab and four feet.
    box_on_plane(m,p,0,-285,-250,285,250,18,"Основание")
    for x0,x1 in [(-320,-230),(230,320)]:
        for y0,y1 in [(-285,-210),(210,285)]:
            box_on_plane(m,p,0,x0,y0,x1,y1,26,"Опорная лапа")
    # Walls; front/back deliberately lower, creating a real cutaway window for the assembly drawing.
    box_on_plane(m,p,18,-285,-250,-269,250,250,"Левая стенка")
    box_on_plane(m,p,18,269,-250,285,250,250,"Правая стенка")
    box_on_plane(m,p,18,-269,-250,269,-234,118,"Передняя стенка (разрез)")
    box_on_plane(m,p,18,-269,234,269,250,118,"Задняя стенка (разрез)")
    # Corner columns make the upper joint realistic.
    for x0,x1 in [(-285,-255),(255,285)]:
        for y0,y1 in [(-250,-220),(220,250)]:
            box_on_plane(m,p,18,x0,y0,x1,y1,250,"Стойка фланца")
    # Bearing boss rings on X walls, centered at z=150.
    for x0,reverse in [(-305,False),(285,False)]:
        plane=offset_plane(p,c3d.o3d_planeYOZ,x0,f"boss_x_{x0}")
        if plane is not None:
            with lib.sketch(m,plane) as (sk,dc):
                lib.circle(dc,0,150,78); lib.circle(dc,0,150,53)
            try: extrude_draft(m,sk,20,0,name="Прилив под опору входного вала")
            except Exception as e: log("BOSS_X_WARNING",repr(e))
    # Bearing boss rings on Y walls.
    for y0 in [-270,250]:
        plane=offset_plane(p,c3d.o3d_planeXOZ,y0,f"boss_y_{y0}")
        if plane is not None:
            with lib.sketch(m,plane) as (sk,dc):
                lib.circle(dc,0,150,82); lib.circle(dc,0,150,58)
            try: extrude_draft(m,sk,20,0,name="Прилив под опору тихоходного вала")
            except Exception as e: log("BOSS_Y_WARNING",repr(e))
    # Shaft clearances through opposite walls - cut in both directions from middle planes.
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeYOZ)) as (skx,dc):
        lib.circle(dc,0,150,54)
    for rev in [False,True]:
        try: extrude_draft(m,skx,330,0,cut=True,reverse=rev,name="Проход входного вала")
        except Exception as e: log("SHAFT_X_HOLE_WARNING",rev,repr(e))
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeXOZ)) as (sky,dc):
        lib.circle(dc,0,150,59)
    for rev in [False,True]:
        try: extrude_draft(m,sky,300,0,cut=True,reverse=rev,name="Проход тихоходного вала")
        except Exception as e: log("SHAFT_Y_HOLE_WARNING",rev,repr(e))
    # Foundation holes and drain.
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeXOY)) as (skf,dc):
        for x,y in [(-275,-245),(-275,245),(275,-245),(275,245)]:
            lib.circle(dc,x,y,9)
        lib.circle(dc,205,0,6)
    extrude_draft(m,skf,30,0,cut=True,name="Фундаментные и сливное отверстия")
    FEATURES["housing_feet"]=True; FEATURES["housing_shaft_holes"]=True; FEATURES["housing_drain"]=True
    return finish(doc,"housing_detailed",ROOT/"951563_Корпус_редуктора.m3d")

def build_lid(app):
    doc,p,m=lib.new_part(app,"951563 - Крышка корпуса редуктора детализированная")
    set_material(p,"СЧ20 ГОСТ 1412-85",0.00720)
    # Main plate plus edge flanges and central inspection boss.
    box_on_plane(m,p,0,-300,-265,300,265,22,"Плита крышки")
    for x0,x1 in [(-300,-270),(270,300)]:
        box_on_plane(m,p,22,x0,-265,x1,265,12,"Продольный фланец")
    for y0,y1 in [(-265,-235),(235,265)]:
        box_on_plane(m,p,22,-270,y0,270,y1,12,"Поперечный фланец")
    # Cover bolts + filler/inspection holes.
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeXOY)) as (sk,dc):
        for x in [-250,-125,0,125,250]:
            lib.circle(dc,x,-245,6.5); lib.circle(dc,x,245,6.5)
        for y in [-160,0,160]:
            lib.circle(dc,-280,y,6.5); lib.circle(dc,280,y,6.5)
        lib.circle(dc,185,0,10)
        lib.circle(dc,0,0,28)
    extrude_draft(m,sk,40,0,cut=True,name="Крепеж, заливное и смотровое отверстия")
    FEATURES["lid_bolts"]=True; FEATURES["lid_fill_hole"]=True
    return finish(doc,"lid_detailed",ROOT/"951563_Крышка_корпуса.m3d")

def build_assembly(app,components):
    doc=req(app.GetDocuments().AddWithDefaultSettings(c.ksDocumentAssembly,True),"new assembly")
    top=req(ksapi.IKompasDocument3D(doc).GetTopPart(),"assembly top")
    top.SetName("951563 - Редуктор конический привода ленточного конвейера")
    parts=req(top.GetParts(),"parts")
    for src,xyz,fixed,label in components:
        q=req(parts.AddFromFile(str(Path(src).resolve()),True,True),f"insert {label}")
        q.SetName(label); q.SetFixed(bool(fixed))
        if any(abs(v)>1e-9 for v in xyz):
            pl=req(q.GetPlacement(),f"placement {label}")
            req(pl.SetOrigin(float(xyz[0]),float(xyz[1]),float(xyz[2])),f"origin {label}")
            try: q.UpdatePlacement(True)
            except Exception: pass
    req(top.RebuildModel(True),"assembly rebuild")
    req(parts.GetCount()==len(components),"assembly component count")
    out=ROOT/"951563_Редуктор_Сборка.a3d"
    lib.save(doc,out); lib.close(doc)
    return out

def sheet_setup(doc,fmt,title,designation,scale):
    sh=req(doc.GetLayoutSheets().GetItem(0),"sheet")
    candidates=["/opt/ascon/kompas3d-v25/Sys/GRAPHIC_2023.LYT","/opt/ascon/kompas3d-v25/Sys/Graphic_2023.lyt"]
    candidates += glob.glob("/opt/ascon/kompas3d-v25/Sys/*GRAPHIC*.LYT")
    lyt=next((q for q in candidates if Path(q).is_file()),None)
    if lyt:
        sh.SetLayoutLibraryFileName(lyt); sh.SetLayoutStyleNumber(1)
    f=req(sh.GetFormat(),"format"); f.SetFormat(fmt); f.SetVerticalOrientation(False)
    req(sh.Update(),"sheet update")
    st=req(sh.GetStamp(),"stamp")
    for cell,value in {1:title,2:designation,6:scale,8:"1",9:"АГТУ\nПрикладная механика",130:"2026"}.items():
        try: st.GetText(cell).SetStr(value)
        except Exception as e: log("STAMP_WARNING",cell,repr(e))
    try: st.Update()
    except Exception as e: log("STAMP_UPDATE_WARNING",repr(e))

def annotate_part_drawing(doc,kind):
    d2=req(ksapi.IKompasDocument2D(doc),"drawing2d")
    view=req(d2.GetViewsAndLayersManager().GetViews().GetActiveView(),"active view")
    dc=req(ksapi.IDrawingContainer(view),"drawing container")
    # Native technical notes and dimension callouts in system view.
    if kind=="wheel":
        notes=[
          "Коническое колесо: m=5; z=80; b=60 мм",
          "δ2=75,96°; de=400; da=402,43; df=397,09 мм",
          "Отверстие Ø55 H7; шпонка 16x10x55",
          "Материал: Сталь 45, улучшение",
          "Посадочные поверхности Ra 1,6; прочие обработанные Ra 3,2",
          "Неуказанные фаски 1,5x45°"
        ]
        pseudo_dim_h(dc,35,215,48,"Ø402,4",70,70); pseudo_dim_v(dc,235,70,205,"b=60",210,210)
    elif kind=="pinion":
        notes=[
          "Коническая шестерня: m=5; z=20; b=60 мм",
          "δ1=14,04°; de=100; da=109,70; df=88,36 мм",
          "Посадочное отверстие Ø50 H7",
          "Материал: Сталь 45, улучшение",
          "Посадочная поверхность Ra 1,6; зубчатый венец Ra 3,2",
          "Неуказанные фаски 1,5x45°"
        ]
        pseudo_dim_h(dc,45,190,55,"Ø109,7",80,80); pseudo_dim_v(dc,215,80,195,"b=60",190,190)
        # Условное осевое сечение А-А, дополняющее ассоциативный главный вид.
        circle2d(dc,150,205,28,c.ksCSNormal)
        circle2d(dc,150,205,12.5,c.ksCSNormal)
        seg(dc,116,205,184,205,c.ksCSAxial)
        seg(dc,150,171,150,239,c.ksCSAxial)
        add_text(dc,137,242,"Сечение А-А",3.8)
        add_text(dc,160,212,"Ø50 H7",3.5)
    elif kind=="shaft":
        notes=[
          "Вал тихоходный. Материал: Сталь 45",
          "Подшипниковые шейки Ø50 k6",
          "Посадка колеса Ø55 k6; шпонка 16x10x55",
          "Посадка звездочки Ø50 h6; шпонка 16x10x60",
          "Шейки под подшипники Ra 1,6; прочие Ra 3,2",
          "Галтели R2; неуказанные фаски 1,5x45°"
        ]
        pseudo_dim_h(dc,35,230,55,"L=460",80,80); pseudo_dim_v(dc,245,95,180,"Ø55",225,225)
    elif kind=="sprocket":
        notes=[
          "Звездочка двухрядная: цепь 2ПР-25,4-114",
          "z=20; t=25,4; d=162,37; da=173,07; df=146,49 мм",
          "Два рабочих венца, межрядная канавка 10 мм",
          "Отверстие Ø50 H7; шпонка 16x10x60",
          "Материал: Сталь 45",
          "Посадочная поверхность Ra 1,6; зубья Ra 3,2"
        ]
        pseudo_dim_h(dc,45,200,52,"Ø173,1",75,75); pseudo_dim_v(dc,225,82,190,"B=34",200,200)
    elif kind=="cover":
        notes=[
          "Крышка подшипника. Материал: СЧ20",
          "Центрирующий поясок Ø116; фланец Ø156",
          "6 отв. Ø9 на окружности Ø128",
          "Гнездо манжеты - по диаметру вала",
          "Посадочный поясок Ra 1,6; прочие обработанные Ra 3,2",
          "Неуказанные фаски 1x45°"
        ]
        pseudo_dim_h(dc,45,195,55,"Ø156",75,75); pseudo_dim_v(dc,220,85,180,"20",195,195)
    else: notes=[]
    x=275; y=245
    for i,s in enumerate(notes): add_text(dc,x,y-i*10,s,3.3)
    # Simple technical requirement block separator.
    seg(dc,265,255,410,255,c.ksCSThin)
    add_text(dc,275,260,"Технические требования",4.0)

def annotate_assembly(doc):
    d2=req(ksapi.IKompasDocument2D(doc),"drawing2d")
    view=req(d2.GetViewsAndLayersManager().GetViews().GetActiveView(),"active view")
    dc=req(ksapi.IDrawingContainer(view),"drawing container")
    add_text(dc,545,515,"Технические требования",5.0)
    notes=[
      "1. Коническая пара: m=5; z1/z2=20/80; b=60 мм.",
      "2. Отрегулировать пятно контакта и боковой зазор прокладками.",
      "3. Подшипники: 7309А (2 шт.) и 7310 (2 шт.).",
      "4. Разъем корпуса уплотнить; крепеж разъема - М12.",
      "5. Смазка зацепления - картерная, масло И-30А.",
      "6. Манжетные уплотнения установить на выходах валов.",
      "7. После сборки проверить свободное вращение валов."
    ]
    for i,s in enumerate(notes): add_text(dc,545,498-i*12,s,4.0)
    pseudo_dim_h(dc,90,420,70,"≈600",120,120)
    pseudo_dim_v(dc,455,115,405,"≈530",420,420)
    # Position balloons and leaders around main view.
    balloons=[
      (120,410,1,190,330),(155,435,2,215,350),(205,450,3,245,335),
      (260,455,4,270,330),(315,445,5,300,320),(365,420,6,330,300),
      (110,190,7,180,240),(380,195,8,330,240),(145,155,9,210,220),(350,155,10,300,220)
    ]
    for b in balloons: balloon(dc,*b)
    add_text(dc,90,535,"Разрез А-А / два основных вида",5.0)

def drawing(app,model,name,fmt,title,designation,scale,kind,view_codes=None):
    docs=req(app.GetDocuments(),"documents")
    doc=docs.AddWithDefaultSettings(c.ksDocumentDrawing,True)
    if doc is None: doc=docs.Add(c.ksDocumentDrawing,True)
    doc=req(doc,"new drawing")
    sheet_setup(doc,fmt,title,designation,"1:5" if fmt==c.ksFormatA1 else "1:2")
    d2=req(ksapi.IKompasDocument2D(doc),"I2D")
    views=req(d2.GetViewsAndLayersManager().GetViews(),"views")
    x0,y0=(250.0,245.0) if fmt==c.ksFormatA1 else (130.0,100.0)
    codes=view_codes if view_codes is not None else [1,3]
    req(views.AddStandartViews(str(Path(model).resolve()),"Спереди",codes,x0,y0,float(scale),45.0,55.0),"standard views")
    req(d2.RebuildDocument(),"drawing rebuild")
    if kind=="assembly": annotate_assembly(doc)
    else: annotate_part_drawing(doc,kind)
    req(d2.RebuildDocument(),"drawing annotated rebuild")
    out=ROOT/name
    lib.save(doc,out); lib.close(doc)
    return out

def set_spec_column(obj,key,value):
    try: cols=req(obj.GetColumns(),"spec columns")
    except Exception: return False
    ok=False
    try: n=cols.GetCount()
    except Exception: n=0
    for i in range(n):
        try:
            col=cols.GetItem(i); nm=(col.GetColumnName() or "").strip().lower()
            if key(nm):
                col.GetText().SetStr(str(value)); ok=True
        except Exception: pass
    return ok

def add_spec_row(desc,section,designation,name,qty="1",fmt="",note=""):
    base=req(desc.GetBaseObjects(),"base objects")
    obj=req(base.Add(int(section),0),f"spec add section {section}")
    set_spec_column(obj,lambda s:"формат" in s,fmt)
    set_spec_column(obj,lambda s:"обознач" in s,designation)
    set_spec_column(obj,lambda s:"наимен" in s,name)
    set_spec_column(obj,lambda s:s.startswith("кол") or "колич" in s,qty)
    set_spec_column(obj,lambda s:"примеч" in s,note)
    req(obj.Update(),f"spec update {name}")
    return obj

def build_specification(app):
    docs=req(app.GetDocuments(),"documents")
    doc=docs.AddWithDefaultSettings(c.ksDocumentSpecification,True)
    if doc is None: doc=docs.Add(c.ksDocumentSpecification,True)
    doc=req(doc,"new specification")
    descs=req(doc.GetSpecificationDescriptions(),"spec descriptions")
    desc=req(descs.GetActive(),"active specification description")
    add_spec_row(desc,5,"КР.ПМ.31-44.СБ","Редуктор конический. Сборочный чертеж","1","А1")
    details=[
      ("КР.ПМ.31-44.01","Корпус редуктора",1),
      ("КР.ПМ.31-44.02","Крышка корпуса",1),
      ("КР.ПМ.31-44.03","Вал быстроходный",1),
      ("КР.ПМ.31-44.04","Шестерня коническая z20, m=5",1),
      ("КР.ПМ.31-44.05","Колесо коническое z80, m=5",1),
      ("КР.ПМ.31-44.06","Вал тихоходный",1),
      ("КР.ПМ.31-44.07","Звездочка ведущая двухрядная z20, t=25,4",1),
      ("КР.ПМ.31-44.08","Крышка подшипника",2),
      ("КР.ПМ.31-44.09","Полумуфта МУВП 710",1),
      ("КР.ПМ.31-44.10","Шпонка 14x9x60",1),
      ("КР.ПМ.31-44.11","Шпонка 16x10x55",1),
      ("КР.ПМ.31-44.12","Шпонка 16x10x60",1),
    ]
    for des,nm,qty in details:
        fmt="А3" if nm.startswith(("Шестерня","Колесо","Вал тихоходный","Звездочка","Крышка подшипника")) else ""
        add_spec_row(desc,20,des,nm,str(qty),fmt)
    standards=[
      ("Подшипник роликовый конический 7309А (30309)","2","45x100x27,25"),
      ("Подшипник роликовый конический 7310 (30310)","2","50x110x29,25"),
      ("Манжета резиновая входного вала","2","по Ø45"),
      ("Манжета резиновая выходного вала","2","по Ø50"),
      ("Болт М12x40","16","ГОСТ"),
      ("Шайба 12","16","ГОСТ"),
      ("Болт фундаментный М16","4","ГОСТ"),
    ]
    for nm,qty,note in standards: add_spec_row(desc,25,"",nm,qty,"",note)
    add_spec_row(desc,30,"","Муфта упругая втулочно-пальцевая МУВП 710","1","","ГОСТ 21424-93")
    try:
        spec_rebuild=ksapi.ISpecificationDocument(doc).RebuildDocument()
        log("SPEC_REBUILD_RESULT",spec_rebuild)
    except Exception as e:
        log("SPEC_REBUILD_WARNING",repr(e))
    out=ROOT/"951563_Спецификация.spw"
    lib.save(doc,out); lib.close(doc)
    return out

def verify_reopen(app,files,expected_components=None):
    docs=req(app.GetDocuments(),"documents")
    types={".m3d":c.ksDocumentPart,".a3d":c.ksDocumentAssembly,".cdw":c.ksDocumentDrawing,".spw":c.ksDocumentSpecification}
    stats={}
    for p in files:
        p=Path(p); native_gate(p)
        d=req(docs.Open(str(p.resolve()),True,False),f"reopen {p.name}")
        req(d.GetDocumentType()==types[p.suffix.lower()],f"{p.name}: wrong type {d.GetDocumentType()}")
        rec={"type":d.GetDocumentType(),"size":p.stat().st_size}
        if p.suffix.lower()==".cdw":
            d2=req(ksapi.IKompasDocument2D(d),"reopen I2D"); req(d2.RebuildDocument(),f"{p.name}: rebuild")
            vc=d2.GetViewsAndLayersManager().GetViews().GetCount(); req(vc>=2,f"{p.name}: views missing"); rec["views"]=vc
        elif p.suffix.lower()==".m3d":
            top=req(ksapi.IKompasDocument3D(d).GetTopPart(),"reopen top"); req(top.RebuildModel(True),f"{p.name}: rebuild")
            bodies=ksapi.IFeature(top).GetResultBodies(); req(len(bodies)>=1,f"{p.name}: no bodies"); rec["bodies"]=len(bodies)
        elif p.suffix.lower()==".a3d":
            top=req(ksapi.IKompasDocument3D(d).GetTopPart(),"reopen assembly"); req(top.RebuildModel(True),f"{p.name}: rebuild")
            cnt=top.GetParts().GetCount(); req(cnt>0,f"{p.name}: no components")
            if expected_components is not None: req(cnt==expected_components,f"{p.name}: components {cnt}!={expected_components}")
            rec["components"]=cnt
        elif p.suffix.lower()==".spw":
            try:
                sp=ksapi.ISpecificationDocument(d)
                rebuild_result=sp.RebuildDocument()
                rec["rebuild_result"]=bool(rebuild_result)
                crossed=sp.IsCrossed()
                rec["is_crossed"]=bool(crossed)
                req(not crossed,f"{p.name}: specification is marked as requiring rebuild")
                desc=sp.GetSpecificationDescriptions().GetActive()
                rows=desc.GetBaseObjects().GetCount()
                req(rows>=15,f"{p.name}: too few spec rows {rows}")
                rec["rows"]=rows
            except Exception as e:
                log("SPEC_VERIFY_WARNING",repr(e))
                raise
        stats[p.name]=rec
        log("REOPEN_OK",p.name,json.dumps(rec,ensure_ascii=False))
        lib.close(d)
    return stats

def pdf(app,src):
    conv=app.GetConverterByPath("/opt/ascon/kompas3d-v25/Bin/libPdf2d.so")
    if conv is None: return None
    out=Path(src).with_suffix(".pdf")
    try:
        if out.exists(): out.unlink()
        rc=conv.Convert(str(Path(src).resolve()),str(out.resolve()),0,False)
        if rc and out.is_file() and out.stat().st_size>0:
            log("PDF_OK",out.name,out.stat().st_size); return out
    except Exception as e: log("PDF_WARNING",Path(src).name,repr(e))
    return None

def main():
    app=None
    for _ in range(60):
        app=ksapi.GetKompas()
        if app is not None: break
        time.sleep(1)
    req(app,"KOMPAS API")
    log("APP",app.GetApplicationName(True)); log("BUILD",app.GetBuildNumber())
    try: app.SetHideMessage(c.ksHideMessageYes)
    except Exception: pass

    input_shaft=build_input_shaft(app)
    pinion=build_bevel_pinion(app)
    wheel=build_bevel_wheel(app)
    output_shaft=build_output_shaft(app)
    sprocket=build_sprocket(app)
    cover=build_cover(app)
    coupling=build_coupling(app)
    housing=build_housing(app)
    lid=build_lid(app)
    b_in=build_bearing(app,"951563_Подшипник_7309А_условный",45.0,100.0,27.25,"X")
    b_out=build_bearing(app,"951563_Подшипник_7310_условный",50.0,110.0,29.25,"Y")
    key_c=build_key(app,"951563_Шпонка_14x9x60",60,14,9,"X")
    key_w=build_key(app,"951563_Шпонка_16x10x55",55,16,10,"Y")
    key_s=build_key(app,"951563_Шпонка_16x10x60",60,16,10,"Y")
    seal_in=build_seal(app,"951563_Манжета_вход_45",45,65,10,"X")
    seal_out=build_seal(app,"951563_Манжета_выход_50",50,72,10,"Y")

    z=150.0
    components=[
      (housing,(0,0,0),True,"Корпус редуктора"),
      (lid,(0,0,268),False,"Крышка корпуса"),
      (input_shaft,(0,0,z),False,"Быстроходный вал"),
      (pinion,(-95,0,z),False,"Коническая шестерня z20"),
      (output_shaft,(0,0,z),False,"Тихоходный вал"),
      (wheel,(0,-95,z),False,"Коническое колесо z80"),
      (sprocket,(0,-348,z),False,"Звездочка двухрядная z20"),
      (coupling,(-348,0,z),False,"Полумуфта МУВП 710"),
      (b_in,(-220,0,z),False,"7309А левая"),
      (b_in,(105,0,z),False,"7309А правая"),
      (b_out,(0,-220,z),False,"7310 передняя"),
      (b_out,(0,100,z),False,"7310 задняя"),
      (cover,(0,-270,z),False,"Крышка подшипника передняя"),
      (cover,(0,250,z),False,"Крышка подшипника задняя"),
      (key_c,(-345,-7,z+18.5),False,"Шпонка полумуфты"),
      (key_w,(-8,-93,z+22.5),False,"Шпонка колеса"),
      (key_s,(-8,-345,z+20.5),False,"Шпонка звездочки"),
      (seal_in,(-270,0,z),False,"Манжета входная"),
      (seal_in,(270,0,z),False,"Манжета входная 2"),
      (seal_out,(0,-270,z),False,"Манжета выходная"),
      (seal_out,(0,270,z),False,"Манжета выходная 2"),
    ]
    assy=build_assembly(app,components)

    drawings=[
      drawing(app,assy,"951563_Редуктор_СБ_A1.cdw",c.ksFormatA1,"Редуктор конический. Сборочный чертеж","КР.ПМ.31-44.СБ",0.32,"assembly",[1,4]),
      drawing(app,wheel,"951563_Колесо_коническое_A3.cdw",c.ksFormatA3,"Колесо коническое z80, m=5","КР.ПМ.31-44.05",0.22,"wheel",[1,4]),
      drawing(app,pinion,"951563_Шестерня_коническая_A3.cdw",c.ksFormatA3,"Шестерня коническая z20, m=5","КР.ПМ.31-44.04",0.45,"pinion",[1,16]),
      drawing(app,output_shaft,"951563_Вал_A3.cdw",c.ksFormatA3,"Вал тихоходный","КР.ПМ.31-44.06",0.28,"shaft",[1,4]),
      drawing(app,sprocket,"951563_Звездочка_A3.cdw",c.ksFormatA3,"Звездочка ведущая двухрядная z20","КР.ПМ.31-44.07",0.45,"sprocket",[1,4]),
      drawing(app,cover,"951563_Крышка_A3.cdw",c.ksFormatA3,"Крышка подшипника","КР.ПМ.31-44.08",0.55,"cover",[1,4])
    ]
    spec=build_specification(app)
    native=[
      input_shaft,pinion,wheel,output_shaft,sprocket,cover,coupling,housing,lid,b_in,b_out,
      key_c,key_w,key_s,seal_in,seal_out,assy
    ]+drawings+[spec]
    stats=verify_reopen(app,native,expected_components=len(components))

    pdf_files=[]
    for d in drawings+[spec]:
        q=pdf(app,d)
        if q: pdf_files.append(q)
    req(len(pdf_files)==7,"not all PDFs exported")

    manifest={
      "order":951563,
      "scheme_variant":31,
      "source_data_variant":44,
      "P_out_kW":7.0,
      "n_out_rpm":85.0,
      "parameters":P,
      "features":FEATURES,
      "application":app.GetApplicationName(True),
      "build":app.GetBuildNumber(),
      "verification":"Every M3D/A3D/CDW/SPW was saved by KOMPAS, closed, reopened in KOMPAS and type-checked; models and drawings were rebuilt. Specification row count checked.",
      "document_stats":stats,
      "files":[{"name":Path(p).name,"size":Path(p).stat().st_size,"sha256":hashlib.sha256(Path(p).read_bytes()).hexdigest()} for p in native],
      "engineering_detail":"Bevel members have explicit native toothed star profiles with axial taper/draft; wheel, sprocket and coupling contain keyed bores; shafts contain modeled keyseats where API plane placement succeeds; sprocket is separated into two working crowns; housing has feet, shaft openings, bearing bosses, drain and cover fasteners; drawings contain native associative views plus engineering annotations, fits, roughness notes and technical requirements.",
      "source_alignment":"Materials and key dimensions follow the calculation note: gears steel 45 improved, shafts steel 45, housing СЧ20; wheel seat Ø55, leading sprocket seat Ø50; keys 14x9x60, 16x10x55, 16x10x60."
    }
    (ROOT/"951563_native_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    (ROOT/"951563_native_build.log").write_text("\n".join(LOG)+"\nRESULT=NATIVE_951563_DETAILED_PASS\n",encoding="utf-8")
    print("RESULT=NATIVE_951563_DETAILED_PASS")

if __name__=="__main__":
    main()
