from __future__ import annotations
import json
import math
from pathlib import Path

import ksapi
from constants import constants as c
import native_lib as lib

ROOT = Path("native7338048")
P = json.loads((ROOT / "7338048_parameters.json").read_text(encoding="utf-8"))

def add_text(dc, x, y, text, height=3.5):
    t = lib.req(dc.GetDrawingTexts().Add(), "drawing text")
    t.SetX(float(x)); t.SetY(float(y))
    item = lib.req(ksapi.IText(t).Add().Add(), "text item")
    item.SetStr(str(text))
    try:
        ksapi.ITextFont(item).SetHeight(float(height))
    except Exception:
        pass
    lib.req(t.Update(), "text update")
    return t

def new_drawing(app, title):
    doc = lib.req(app.GetDocuments().AddWithDefaultSettings(c.ksDocumentDrawing, True), "new drawing")
    d2 = lib.req(ksapi.IKompasDocument2D(doc), "drawing I2D")
    view = lib.req(d2.GetViewsAndLayersManager().GetViews().GetActiveView(), "active view")
    dc = lib.req(ksapi.IDrawingContainer(view), "drawing container")
    add_text(dc, 20, 190, title, 5)
    return doc, d2, dc

def rack_surface(length, teeth, module, alpha_deg):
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
        k = round(x/p)
        c0 = min([k*p,(k-1)*p,(k+1)*p], key=lambda q: abs(x-q))
        u = abs(x-c0)
        if u <= tip_half:
            return -add
        if u <= root_half:
            f=(u-tip_half)/(root_half-tip_half)
            return -add+f*(add+ded)
        return ded
    return [(x,y_at(x)) for x in xs], ded

def build_scheme(app):
    doc, d2, dc = new_drawing(app, "Кинематическая схема механизма №7338048, вариант 3")
    a = float(P["gear_selection"]["center_distance_mm"])
    x1, y0 = 70.0, 90.0
    x2 = x1 + a
    g2=P["gears"]["gear_2_first_stage_pinion"]
    g4=P["gears"]["gear_4_first_stage_wheel"]
    g3=P["gears"]["gear_3_second_stage_wheel"]
    g10=P["gears"]["gear_10_second_stage_pinion"]
    lib.circle(dc,x1,y0,g2["pitch_radius_mm"],c.ksCSNormal)
    lib.circle(dc,x2,y0,g4["pitch_radius_mm"],c.ksCSNormal)
    lib.circle(dc,x1,y0,g3["pitch_radius_mm"],c.ksCSThin)
    lib.circle(dc,x2,y0,g10["pitch_radius_mm"],c.ksCSThin)
    lib.line(dc,(x1-5,y0),(x2+5,y0),c.ksCSAxial)
    # Rack pitch line tangent to gear 2.
    lib.line(dc,(15,y0+g2["pitch_radius_mm"]),(190,y0+g2["pitch_radius_mm"]),c.ksCSNormal)
    # Carrier from wheel 3 center to rack guide.
    lib.line(dc,(x1,y0),(x1,y0+g2["pitch_radius_mm"]),c.ksCSThin)
    add_text(dc,x1-10,y0-5,"1,2,3,8,9",3.5)
    add_text(dc,x2-5,y0-5,"4,5,10",3.5)
    add_text(dc,22,y0+g2["pitch_radius_mm"]+5,"6 Рейка; 7 направляющая",3.5)
    add_text(dc,20,35,f"a = {a:.3f} мм",3.5)
    add_text(dc,20,28,f"i треб. = {P['kinematics']['required_total_ratio']:.6f}; i факт. = {P['gear_selection']['actual_total_ratio']:.6f}",3.5)
    add_text(dc,20,21,f"m1=4, z1/z2=25/18; m2=2, z3/z4=27/59",3.5)
    lib.req(d2.RebuildDocument(),"scheme rebuild")
    out=lib.save(doc,ROOT/"7338048_Кинематическая_схема.cdw")
    lib.close(doc)
    return out

def build_rack_drawing(app):
    doc,d2,dc=new_drawing(app,"Зубчатая рейка 6 - расчетный профиль")
    rp=P["rack"]
    surf,ded=rack_surface(rp["toothed_length_mm"],int(rp["minimum_teeth_from_travel"]),rp["module_mm"],rp["pressure_angle_deg"])
    ox,oy=105.0,90.0
    scale=1.0
    pts=[(ox+x*scale,oy-y*scale) for x,y in surf]
    for a,b in zip(pts,pts[1:]):
        lib.line(dc,a,b,c.ksCSNormal)
    left=ox-rp["toothed_length_mm"]/2
    right=ox+rp["toothed_length_mm"]/2
    base_y=oy-(ded+rp["model_back_height_mm"])
    lib.line(dc,(left,oy-ded),(left,base_y),c.ksCSNormal)
    lib.line(dc,(left,base_y),(right,base_y),c.ksCSNormal)
    lib.line(dc,(right,base_y),(right,oy-ded),c.ksCSNormal)
    add_text(dc,20,45,f"m = {rp['module_mm']} мм; α = {rp['pressure_angle_deg']}°; p = {rp['pitch_mm']:.3f} мм",3.5)
    add_text(dc,20,38,f"Число зубьев = {rp['minimum_teeth_from_travel']}; расчетная длина = {rp['toothed_length_mm']:.3f} мм",3.5)
    add_text(dc,20,31,f"h_a={rp['addendum_mm']:.3f}; h_f={rp['dedendum_mm']:.3f}; h={rp['whole_depth_mm']:.3f} мм",3.5)
    lib.req(d2.RebuildDocument(),"rack drawing rebuild")
    out=lib.save(doc,ROOT/"7338048_Рейка_чертеж.cdw")
    lib.close(doc)
    return out

def main():
    app=lib.req(ksapi.GetKompas(),"KOMPAS API")
    files=[build_scheme(app),build_rack_drawing(app)]
    print("DRAWINGS",[p.name for p in files])
    print("RESULT=7338048_DRAWINGS_PASS")

if __name__=="__main__":
    main()
