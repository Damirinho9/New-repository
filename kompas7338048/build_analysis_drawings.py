from __future__ import annotations
import json, math
from pathlib import Path

import ksapi
from constants import constants as c
import native_lib as lib

ROOT=Path("native7338048")
P=json.loads((ROOT/"7338048_parameters.json").read_text(encoding="utf-8"))

def add_text(dc,x,y,text,height=3.2):
    t=lib.req(dc.GetDrawingTexts().Add(),"text")
    t.SetX(float(x)); t.SetY(float(y))
    it=lib.req(ksapi.IText(t).Add().Add(),"text item")
    it.SetStr(str(text))
    try: ksapi.ITextFont(it).SetHeight(float(height))
    except Exception: pass
    lib.req(t.Update(),"text update")
    return t

def arrow(dc,x1,y1,x2,y2,label=None,scale_head=3.0):
    lib.line(dc,(x1,y1),(x2,y2),c.ksCSNormal)
    a=math.atan2(y2-y1,x2-x1)
    h=scale_head
    for s in (-1,1):
        aa=a+math.pi+s*0.45
        lib.line(dc,(x2,y2),(x2+h*math.cos(aa),y2+h*math.sin(aa)),c.ksCSNormal)
    if label:
        add_text(dc,(x1+x2)/2+2,(y1+y2)/2+2,label,2.8)

def new_drawing(app,title):
    doc=lib.req(app.GetDocuments().AddWithDefaultSettings(c.ksDocumentDrawing,True),"new drawing")
    d2=lib.req(ksapi.IKompasDocument2D(doc),"I2D")
    view=lib.req(d2.GetViewsAndLayersManager().GetViews().GetActiveView(),"active view")
    dc=lib.req(ksapi.IDrawingContainer(view),"drawing container")
    add_text(dc,15,195,title,4.8)
    return doc,d2,dc

def kinematics(phi_deg):
    i=float(P["gear_selection"]["actual_total_ratio"])
    w1=math.radians(float(P["source"]["input_speed_deg_s"]))
    wh=w1/i
    r=float(P["source"]["first_stage_pinion_pitch_diameter_mm"])/2.0
    phi=math.radians(phi_deg)
    t=phi/wh if wh else 0.0
    th=w1*t
    l=r*(th-phi)
    er=(math.cos(phi),math.sin(phi))
    et=(-math.sin(phi),math.cos(phi))
    x=r*er[0]+l*et[0]
    y=r*er[1]+l*et[1]
    v_t=r*w1
    v_r=-l*wh
    vx=v_t*et[0]+v_r*er[0]
    vy=v_t*et[1]+v_r*er[1]
    a_r=-r*wh*(2*w1-wh)
    a_t=-l*wh*wh
    ax=a_r*er[0]+a_t*et[0]
    ay=a_r*er[1]+a_t*et[1]
    return {"phi":phi,"theta1":th,"t":t,"l":l,"er":er,"et":et,"x":x,"y":y,
            "vx":vx,"vy":vy,"v":math.hypot(vx,vy),
            "ax":ax,"ay":ay,"a":math.hypot(ax,ay),"a_r":a_r,"a_t":a_t}

def build_positions(app):
    doc,d2,dc=new_drawing(app,"Положения механизма - вариант 3")
    ox,oy=90.0,85.0
    sc=0.70
    r=float(P["source"]["first_stage_pinion_pitch_diameter_mm"])/2.0
    lib.circle(dc,ox,oy,r*sc,c.ksCSThin)
    add_text(dc,15,182,"Положения водила: 0, 15, 30, 45, 60, 75, 90°",3.1)
    for phi_deg in range(0,91,15):
        k=kinematics(phi_deg); er=k["er"]; et=k["et"]; l=k["l"]
        # tangent rack segment, longer than actual overhang for readability
        a=-35.0
        b=max(55.0,l+18.0)
        x1=ox+sc*(r*er[0]+a*et[0]); y1=oy+sc*(r*er[1]+a*et[1])
        x2=ox+sc*(r*er[0]+b*et[0]); y2=oy+sc*(r*er[1]+b*et[1])
        lib.line(dc,(x1,y1),(x2,y2),c.ksCSNormal)
        ex=ox+sc*k["x"]; ey=oy+sc*k["y"]
        lib.circle(dc,ex,ey,1.2,c.ksCSNormal)
        lib.line(dc,(ox,oy),(ox+sc*r*er[0],oy+sc*r*er[1]),c.ksCSThin)
        add_text(dc,ex+2,ey+2,f"{phi_deg}°",2.5)
    add_text(dc,15,20,f"iф={P['gear_selection']['actual_total_ratio']:.6f}; a={P['gear_selection']['center_distance_mm']:.1f} мм",3.0)
    lib.req(d2.RebuildDocument(),"positions rebuild")
    out=lib.save(doc,ROOT/"7338048_Положения_механизма.cdw"); lib.close(doc); return out

def build_trajectory(app):
    doc,d2,dc=new_drawing(app,"Траектория характерной точки A рейки")
    ox,oy=65.0,70.0
    sc=0.75
    points=[]
    for phi_deg in range(0,91,3):
        k=kinematics(phi_deg); points.append((ox+sc*k["x"],oy+sc*k["y"]))
    for a,b in zip(points,points[1:]): lib.line(dc,a,b,c.ksCSNormal)
    # axes
    lib.line(dc,(15,oy),(190,oy),c.ksCSThin); lib.line(dc,(ox,20),(ox,165),c.ksCSThin)
    add_text(dc,191,oy-2,"X",3); add_text(dc,ox+2,166,"Y",3)
    for phi_deg in range(0,91,15):
        k=kinematics(phi_deg); x=ox+sc*k["x"]; y=oy+sc*k["y"]
        lib.circle(dc,x,y,1.4,c.ksCSNormal)
        add_text(dc,x+2,y+2,f"A{phi_deg//15}",2.7)
    add_text(dc,15,182,"A0...A6 соответствуют углам водила 0...90° с шагом 15°.",3.0)
    lib.req(d2.RebuildDocument(),"trajectory rebuild")
    out=lib.save(doc,ROOT/"7338048_Траектория_точки.cdw"); lib.close(doc); return out

def build_velocity(app):
    doc,d2,dc=new_drawing(app,"План скоростей характерной точки A")
    base_x=25.0
    y0=165.0
    sv=2.2 # drawing mm per mm/s
    for idx,phi_deg in enumerate(range(0,91,15)):
        k=kinematics(phi_deg)
        bx=base_x+(idx%4)*65.0
        by=y0-(idx//4)*80.0
        arrow(dc,bx,by,bx+k["vx"]*sv,by+k["vy"]*sv,f"vA={k['v']:.2f}")
        # relative component = net slider speed along tangent
        i=float(P["gear_selection"]["actual_total_ratio"])
        w1=math.radians(float(P["source"]["input_speed_deg_s"]))
        wh=w1/i
        r=float(P["source"]["first_stage_pinion_pitch_diameter_mm"])/2.0
        vr=r*(w1-wh)
        et=k["et"]
        arrow(dc,bx,by,bx+vr*et[0]*sv,by+vr*et[1]*sv,"vотн",2.3)
        add_text(dc,bx-4,by-10,f"φ={phi_deg}°",2.8)
    add_text(dc,15,187,"Векторы построены в едином масштабе. vA = vпер + vотн.",3.0)
    lib.req(d2.RebuildDocument(),"velocity rebuild")
    out=lib.save(doc,ROOT/"7338048_План_скоростей.cdw"); lib.close(doc); return out

def build_accel(app):
    doc,d2,dc=new_drawing(app,"План ускорений характерной точки A")
    base_x=25.0
    y0=165.0
    sa=4.5 # drawing mm per mm/s2
    for idx,phi_deg in enumerate(range(0,91,15)):
        k=kinematics(phi_deg)
        bx=base_x+(idx%4)*65.0
        by=y0-(idx//4)*80.0
        arrow(dc,bx,by,bx+k["ax"]*sa,by+k["ay"]*sa,f"aA={k['a']:.2f}")
        add_text(dc,bx-4,by-10,f"φ={phi_deg}°",2.8)
    add_text(dc,15,187,"ω1 и ωH постоянны: угловые ускорения равны нулю.",3.0)
    lib.req(d2.RebuildDocument(),"accel rebuild")
    out=lib.save(doc,ROOT/"7338048_План_ускорений.cdw"); lib.close(doc); return out

def build_force(app):
    doc,d2,dc=new_drawing(app,"Силовая схема рейки и перемещаемого тела")
    phi_deg=45
    k=kinematics(phi_deg)
    ox,oy=90.0,85.0
    sc=0.75
    r=float(P["source"]["first_stage_pinion_pitch_diameter_mm"])/2.0
    er,et=k["er"],k["et"]
    # pitch circle and rack
    lib.circle(dc,ox,oy,r*sc,c.ksCSThin)
    a,b=-45,65
    lib.line(dc,(ox+sc*(r*er[0]+a*et[0]),oy+sc*(r*er[1]+a*et[1])),
                (ox+sc*(r*er[0]+b*et[0]),oy+sc*(r*er[1]+b*et[1])),c.ksCSNormal)
    px=ox+sc*k["x"]; py=oy+sc*k["y"]
    lib.circle(dc,px,py,2,c.ksCSNormal)
    # symbolic force directions
    arrow(dc,px,py,px+35*et[0],py+35*et[1],"Ft / R")
    arrow(dc,px,py,px-28*er[0],py-28*er[1],"Fn")
    arrow(dc,px,py,px,py-35,"G=mg")
    arrow(dc,px,py,px-18*k["ax"]/max(k["a"],1e-9),py-18*k["ay"]/max(k["a"],1e-9),"Ф=-ma")
    add_text(dc,15,180,"Численная нагрузка однозначно задана только массой m=3 кг.",3.0)
    add_text(dc,15,173,"G=29.42 Н. Направление внешнего сопротивления и трение в задании не определены.",3.0)
    add_text(dc,15,166,"Для контрольного худшего случая вдоль рейки можно принять R=G; это допущение, не исходное условие.",3.0)
    lib.req(d2.RebuildDocument(),"force rebuild")
    out=lib.save(doc,ROOT/"7338048_Силовая_схема.cdw"); lib.close(doc); return out

def main():
    app=lib.req(ksapi.GetKompas(),"KOMPAS API")
    files=[build_positions(app),build_trajectory(app),build_velocity(app),build_accel(app),build_force(app)]
    print("ANALYSIS_DRAWINGS",[p.name for p in files])
    print("RESULT=7338048_ANALYSIS_DRAWINGS_PASS")

if __name__=="__main__":
    main()
