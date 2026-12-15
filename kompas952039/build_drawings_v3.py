from __future__ import annotations
from pathlib import Path
import hashlib, json, math, sys, time, zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import ksapi
from constants import constants as c
import build_drawings_v2 as base

OUT = Path('final952039').resolve()
OUT.mkdir(parents=True, exist_ok=True)
LOG = []

def req(v, msg):
    return base.req(v, msg)

def log(*a):
    s = ' '.join(str(x) for x in a)
    print(s, flush=True)
    LOG.append(s)

def seg(dc, x1, y1, x2, y2, style=None):
    return base.seg(dc, x1, y1, x2, y2, style)

def circle(dc, xc, yc, r, style=None, axes=False):
    return base.circle(dc, xc, yc, r, style, axes)

def text(dc, x, y, s, h=3.0):
    return base.text(dc, x, y, s, h)

def ldim(sc, x1, y1, x2, y2, x3, y3, orient, nominal=None, prefix=None, under=None):
    return base.ldim(sc, x1, y1, x2, y2, x3, y3, orient, nominal, prefix, under)

def ddim(sc, xc, yc, r, ang=0, nominal=None, prefix=None, half=False, text_at=None):
    return base.ddim(sc, xc, yc, r, ang, nominal, prefix, half, text_at)

def new_drawing(app, fmt, title, designation, scale, material=''):
    return base.new_drawing(app, fmt, title, designation, scale, material)

def native_gate(p):
    return base.native_gate(p)

def save_drawing(app, doc, d2, path, min_dims):
    return base.save_drawing(app, doc, d2, path, min_dims)

def rect(dc, x0, y0, x1, y1, style=None):
    seg(dc, x0, y0, x1, y0, style)
    seg(dc, x1, y0, x1, y1, style)
    seg(dc, x1, y1, x0, y1, style)
    seg(dc, x0, y1, x0, y0, style)

def poly(dc, pts, style=None, closed=False):
    for a, b in zip(pts, pts[1:]):
        seg(dc, a[0], a[1], b[0], b[1], style)
    if closed and len(pts) > 2:
        seg(dc, pts[-1][0], pts[-1][1], pts[0][0], pts[0][1], style)

def center_cross(dc, xc, yc, rx, ry=None):
    if ry is None:
        ry = rx
    seg(dc, xc-rx, yc, xc+rx, yc, c.ksCSAxial)
    seg(dc, xc, yc-ry, xc, yc+ry, c.ksCSAxial)

def hatch_rect(dc, x0, y0, x1, y1, spacing=5.0, reverse=False):
    if x1 < x0:
        x0, x1 = x1, x0
    if y1 < y0:
        y0, y1 = y1, y0
    h = y1-y0
    if h <= 0 or x1 <= x0:
        return
    t = x0-h
    while t <= x1:
        pts = []
        if not reverse:
            cand = [(t, y0), (t+h, y1), (x0, y0+x0-t), (x1, y0+x1-t)]
        else:
            cand = [(t, y0), (t-h, y1), (x0, y0+t-x0), (x1, y0+t-x1)]
        for x, y in cand:
            if x0-1e-7 <= x <= x1+1e-7 and y0-1e-7 <= y <= y1+1e-7:
                if not any(abs(x-p[0])<1e-6 and abs(y-p[1])<1e-6 for p in pts):
                    pts.append((x,y))
        if len(pts) >= 2:
            best = None
            for i in range(len(pts)):
                for j in range(i+1, len(pts)):
                    d = (pts[i][0]-pts[j][0])**2 + (pts[i][1]-pts[j][1])**2
                    if best is None or d > best[0]:
                        best = (d, pts[i], pts[j])
            if best and best[0] > 1e-6:
                seg(dc, best[1][0], best[1][1], best[2][0], best[2][1], c.ksCSThin)
        t += spacing

def hatch_circle(dc, xc, yc, r, spacing=5.0, reverse=False, cut=None):
    step = spacing
    d = -r*math.sqrt(2)
    while d <= r*math.sqrt(2)+1e-9:
        s = -1.0 if reverse else 1.0
        b = yc - s*xc + d*math.sqrt(2)
        A = 2.0
        B = 2.0*(s*(b-yc)-xc)
        C = xc*xc + (b-yc)*(b-yc) - r*r
        disc = B*B - 4*A*C
        if disc >= 0:
            sd = math.sqrt(max(0.0,disc))
            xs = [(-B-sd)/(2*A), (-B+sd)/(2*A)]
            pts = [(x, s*x+b) for x in xs]
            if cut:
                mx=(pts[0][0]+pts[1][0])/2; my=(pts[0][1]+pts[1][1])/2
                x0,y0,x1,y1=cut
                if x0 <= mx <= x1 and y0 <= my <= y1:
                    d += step; continue
            seg(dc, pts[0][0], pts[0][1], pts[1][0], pts[1][1], c.ksCSThin)
        d += step

def table(dc, x0, y_top, widths, row_h, rows, font=2.6):
    total = sum(widths)
    y_bot = y_top - row_h*len(rows)
    rect(dc, x0, y_bot, x0+total, y_top, c.ksCSThin)
    xx=x0
    for w in widths[:-1]:
        xx += w
        seg(dc, xx, y_bot, xx, y_top, c.ksCSThin)
    for i in range(1,len(rows)):
        yy=y_top-i*row_h
        seg(dc,x0,yy,x0+total,yy,c.ksCSThin)
    for i,row in enumerate(rows):
        yy=y_top-(i+0.72)*row_h
        xx=x0
        for j,cell in enumerate(row):
            text(dc,xx+1.5,yy,str(cell),font)
            xx += widths[j]

def leader(dc, x_txt, y_txt, x_anchor, y_anchor, label, h=3.4):
    text(dc,x_txt,y_txt,str(label),h)
    seg(dc,x_txt+4,y_txt+1,x_anchor,y_anchor,c.ksCSThin)

def section_marker(dc, x, y_top, y_bot, label):
    seg(dc,x,y_bot,x,y_top,c.ksCSThin)
    seg(dc,x-4,y_top-3,x,y_top,c.ksCSThin)
    seg(dc,x+4,y_top-3,x,y_top,c.ksCSThin)
    seg(dc,x-4,y_bot+3,x,y_bot,c.ksCSThin)
    seg(dc,x+4,y_bot+3,x,y_bot,c.ksCSThin)
    text(dc,x-3,y_top+4,label,3.2)
    text(dc,x-3,y_bot-7,label,3.2)

def stepped_profile(dc, xs, rs, ox, oy, k, keyway=None, grooves=None):
    top=[]
    for i,r in enumerate(rs):
        x0,x1=xs[i],xs[i+1]
        if not top: top.append((x0,r))
        top.append((x1,r))
        if i+1<len(rs): top.append((x1,rs[i+1]))
    pts=top+[(x,-y) for x,y in reversed(top)]
    pts=[(ox+x*k,oy+y*k) for x,y in pts]
    poly(dc,pts,c.ksCSNormal,True)
    seg(dc,ox+(xs[0]-15)*k,oy,ox+(xs[-1]+15)*k,oy,c.ksCSAxial)
    for i in range(1,len(xs)-1):
        x=ox+xs[i]*k
        r1=rs[i-1]*k; r2=rs[i]*k
        rr=min(r1,r2)
        if abs(r1-r2)>1:
            seg(dc,x-1.7,oy+rr,x,oy+rr+1.7,c.ksCSThin)
            seg(dc,x-1.7,oy-rr,x,oy-rr-1.7,c.ksCSThin)
    if keyway:
        x0,x1,wdepth=keyway
        r=max(rs)*k
        seg(dc,ox+x0*k,oy+r,ox+x1*k,oy+r,c.ksCSNormal)
        seg(dc,ox+x0*k,oy+r,ox+x0*k,oy+r-wdepth*k,c.ksCSNormal)
        seg(dc,ox+x0*k,oy+r-wdepth*k,ox+x1*k,oy+r-wdepth*k,c.ksCSNormal)
        seg(dc,ox+x1*k,oy+r-wdepth*k,ox+x1*k,oy+r,c.ksCSNormal)
    if grooves:
        for gx,depth,width in grooves:
            x0=ox+(gx-width/2)*k; x1=ox+(gx+width/2)*k
            for sign in (1,-1):
                yy=oy+sign*(max(rs)*k)
                seg(dc,x0,yy,x0,yy-sign*depth*k,c.ksCSThin)
                seg(dc,x0,yy-sign*depth*k,x1,yy-sign*depth*k,c.ksCSThin)
                seg(dc,x1,yy-sign*depth*k,x1,yy,c.ksCSThin)

def section_keyway(dc, sc, xc, yc, r, key_w, key_d, dia, label, scale=1.0):
    rr=r*scale
    circle(dc,xc,yc,rr,c.ksCSNormal,axes=True)
    hatch_circle(dc,xc,yc,rr,5.0,False)
    kw=key_w*scale/2
    kd=key_d*scale
    seg(dc,xc-kw,yc+rr,xc-kw,yc+rr-kd,c.ksCSNormal)
    seg(dc,xc+kw,yc+rr,xc+kw,yc+rr-kd,c.ksCSNormal)
    seg(dc,xc-kw,yc+rr-kd,xc+kw,yc+rr-kd,c.ksCSNormal)
    text(dc,xc-8,yc+rr+10,label,3.2)
    ddim(sc,xc,yc,rr,20,dia,half=False)
    ldim(sc,xc-kw,yc+rr-kd,xc+kw,yc+rr-kd,xc,yc+rr+8,c.ksLinDHorizontal,key_w)

def draw_shaft(app):
    doc,d2,dc,sc=new_drawing(app,c.ksFormatA3,'Вал выходной','КР.ПМ.15.03.02.87.03','1:2','Сталь 45 ГОСТ 1050-2013')
    text(dc,25,276,'Главный вид',3.3)
    ox,oy,k=165,205,0.45
    xs=[-220,-130,-60,60,130,220]; rs=[42.5,45,50,45,42.5]
    stepped_profile(dc,xs,rs,ox,oy,k,keyway=(-55,55,8),grooves=[(-63,2.5,4),(63,2.5,4)])
    x0=ox-55*k; x1=ox+55*k; yk=oy+50*k-8*k
    seg(dc,x0,yk,x1,yk,c.ksCSNormal)
    vals=[90,70,120,70,90]
    for i,(a,b) in enumerate(zip(xs,xs[1:])):
        yy=oy-42-12*(i%2)
        ldim(sc,ox+a*k,oy,ox+b*k,oy,ox+(a+b)*k/2,yy,c.ksLinDHorizontal,vals[i])
    ldim(sc,ox+xs[0]*k,oy,ox+xs[-1]*k,oy,ox,oy-75,c.ksLinDHorizontal,440)
    for x,r,val,fit,yoff in [(-175,42.5,85,'h6',-58),(-95,45,90,'k6',-18),(0,50,100,'k6',28),(95,45,90,'k6',62),(175,42.5,85,'h6',92)]:
        xx=ox+x*k
        ldim(sc,xx,oy-r*k,xx,oy+r*k,ox+yoff,oy,c.ksLinDVertical,val,prefix='Ø')
        text(dc,ox+yoff+3,oy+r*k+8,f'Ø{val} {fit}',2.7)
    section_marker(dc,ox-95*k,oy+32,oy-32,'A')
    section_marker(dc,ox+10*k,oy+35,oy-35,'Б')
    section_keyway(dc,sc,95,78,45,28,8,90,'А-А',0.75)
    section_keyway(dc,sc,205,78,50,28,8,100,'Б-Б',0.70)
    text(dc,258,268,'Технические требования',3.2)
    notes=[
        '1. Посадка колеса Ø100 k6; Ra 1,6.',
        '2. Подшипниковые шейки Ø90 k6; Ra 1,6.',
        '3. Выходные концы Ø85 h6; Ra 3,2.',
        '4. Шпоночный паз 28×16, рабочая длина 110 мм.',
        '5. Галтели R3...5. Неуказанные фаски 1×45°.',
        '6. Неуказанные предельные отклонения по ГОСТ 30893.1-m.'
    ]
    yy=259
    for n in notes:
        text(dc,258,yy,n,2.55); yy-=5.1
    text(dc,145,240,'Ra 1,6',2.5); seg(dc,152,237,152,229,c.ksCSThin)
    text(dc,198,240,'Ra 1,6',2.5); seg(dc,205,237,205,229,c.ksCSThin)
    text(dc,78,238,'Ra 3,2',2.5); seg(dc,84,235,84,225,c.ksCSThin)
    text(dc,25,48,'Сечения выполнены перпендикулярно оси вала. Шпоночный паз показан по рабочему профилю.',2.6)
    return save_drawing(app,doc,d2,OUT/'952039_Вал_A3.cdw',15)

def draw_worm(app):
    doc,d2,dc,sc=new_drawing(app,c.ksFormatA3,'Вал-червяк','КР.ПМ.15.03.02.87.02','1:2','Сталь 45 ГОСТ 1050-2013')
    ox,oy,k=155,205,0.39
    xs=[-205,-125,-60,150,215,285]; rs=[22.5,27.5,75,27.5,22.5]
    stepped_profile(dc,xs,rs,ox,oy,k,keyway=(-200,-130,4.5),grooves=[(-62,2.0,4),(152,2.0,4)])
    x0=ox-60*k; x1=ox+150*k
    for r,style in [(75,c.ksCSNormal),(62.5,c.ksCSDashed),(47.5,c.ksCSThin)]:
        seg(dc,x0,oy+r*k,x1,oy+r*k,style)
        seg(dc,x0,oy-r*k,x1,oy-r*k,style)
    pitch=18*k
    xx=x0-10
    while xx < x1:
        seg(dc,max(xx,x0),oy-75*k,min(xx+pitch,x1),oy+75*k,c.ksCSThin)
        xx += pitch
    text(dc,x0,oy+40,'Червячная нарезка',2.6)
    vals=[80,65,210,65,70]
    for i,(a,b) in enumerate(zip(xs,xs[1:])):
        ldim(sc,ox+a*k,oy,ox+b*k,oy,ox+(a+b)*k/2,oy-58-11*(i%2),c.ksLinDHorizontal,vals[i])
    ldim(sc,ox+xs[0]*k,oy,ox+xs[-1]*k,oy,ox+40*k,oy-88,c.ksLinDHorizontal,490)
    for x,r,val,fit,xoff in [(-165,22.5,45,'h6',-55),(-92,27.5,55,'k6',-10),(45,75,150,'',35),(182,27.5,55,'k6',82),(250,22.5,45,'h6',120)]:
        xx=ox+x*k
        ldim(sc,xx,oy-r*k,xx,oy+r*k,ox+xoff,oy,c.ksLinDVertical,val,prefix='Ø')
        if fit: text(dc,ox+xoff+2,oy+r*k+8,f'Ø{val} {fit}',2.5)
    section_marker(dc,ox-165*k,oy+32,oy-32,'A')
    section_marker(dc,ox-92*k,oy+32,oy-32,'Б')
    section_keyway(dc,sc,90,78,22.5,14,4.5,45,'А-А',1.25)
    circle(dc,190,78,27.5,c.ksCSNormal,axes=True); hatch_circle(dc,190,78,27.5,4.8,True)
    text(dc,181,113,'Б-Б',3.2); ddim(sc,190,78,27.5,20,55)
    rows=[
        ('Параметр','Обозн.','Значение'),('Модуль','m','12,5 мм'),('Число заходов','z1','2'),
        ('Коэф. диаметра','q','10'),('Делительный Ø','d1','125 мм'),('Ø вершин','da1','150 мм'),
        ('Ø впадин','df1','95 мм'),('Длина нарезки','b1','210 мм')]
    table(dc,252,274,[61,32,62],6.0,rows,2.35)
    text(dc,252,219,'Посадки: Ø55 k6 под подшипники; Ø45 h6 под шкив.',2.6)
    text(dc,252,214,'Паз 14×9×70. Галтели R3...5. Фаски 1×45°.',2.6)
    text(dc,252,209,'Неуказанная шероховатость Ra 6,3.',2.6)
    return save_drawing(app,doc,d2,OUT/'952039_Червяк_A3.cdw',12)

def draw_wheel(app):
    doc,d2,dc,sc=new_drawing(app,c.ksFormatA3,'Колесо червячное','КР.ПМ.15.03.02.87.01','1:3','Венец БрА9Ж3Л; ступица Сталь 45')
    xc,yc,k=112,180,0.29
    radii=[293.75,281.25,266.25,245,220,95,50]
    styles=[c.ksCSNormal,c.ksCSDashed,c.ksCSThin,c.ksCSNormal,c.ksCSThin,c.ksCSNormal,c.ksCSNormal]
    for r,st in zip(radii,styles): circle(dc,xc,yc,r*k,st)
    center_cross(dc,xc,yc,95,95)
    kw=14*k; ytop=yc+50*k
    seg(dc,xc-kw,ytop,xc-kw,ytop+8*k,c.ksCSNormal); seg(dc,xc+kw,ytop,xc+kw,ytop+8*k,c.ksCSNormal); seg(dc,xc-kw,ytop+8*k,xc+kw,ytop+8*k,c.ksCSNormal)
    text(dc,62,274,'Вид спереди',3.2)
    ddim(sc,xc,yc,293.75*k,20,587.5,half=True,text_at=315*k)
    ddim(sc,xc,yc,281.25*k,55,562.5,half=True,text_at=305*k)
    ddim(sc,xc,yc,266.25*k,95,532.5,half=True,text_at=294*k)
    ddim(sc,xc,yc,245*k,118,490,half=True,text_at=275*k)
    ddim(sc,xc,yc,220*k,160,440,half=True,text_at=255*k)
    ddim(sc,xc,yc,95*k,205,190,half=True,text_at=125*k)
    ddim(sc,xc,yc,50*k,145,100,half=True,text_at=85*k)
    ldim(sc,xc-kw,ytop+8*k,xc+kw,ytop+8*k,xc,ytop+18*k,c.ksLinDHorizontal,28)
    ox,oy,ks=300,180,0.29
    rect(dc,ox-55*ks,oy-293.75*ks,ox+55*ks,oy+293.75*ks,c.ksCSNormal)
    seg(dc,ox-55*ks,oy-50*ks,ox+55*ks,oy-50*ks,c.ksCSNormal); seg(dc,ox-55*ks,oy+50*ks,ox+55*ks,oy+50*ks,c.ksCSNormal)
    seg(dc,ox-55*ks,oy-95*ks,ox+55*ks,oy-95*ks,c.ksCSNormal); seg(dc,ox-55*ks,oy+95*ks,ox+55*ks,oy+95*ks,c.ksCSNormal)
    seg(dc,ox-12*ks,oy-220*ks,ox-12*ks,oy-95*ks,c.ksCSNormal); seg(dc,ox+12*ks,oy-220*ks,ox+12*ks,oy-95*ks,c.ksCSNormal)
    seg(dc,ox-12*ks,oy+95*ks,ox-12*ks,oy+220*ks,c.ksCSNormal); seg(dc,ox+12*ks,oy+95*ks,ox+12*ks,oy+220*ks,c.ksCSNormal)
    seg(dc,ox-55*ks,oy-220*ks,ox+55*ks,oy-220*ks,c.ksCSNormal); seg(dc,ox-55*ks,oy+220*ks,ox+55*ks,oy+220*ks,c.ksCSNormal)
    center_cross(dc,ox,oy,55,95)
    hatch_rect(dc,ox-55*ks,oy+50*ks,ox+55*ks,oy+95*ks,4.0,False)
    hatch_rect(dc,ox-55*ks,oy-95*ks,ox+55*ks,oy-50*ks,4.0,False)
    hatch_rect(dc,ox-12*ks,oy+95*ks,ox+12*ks,oy+220*ks,4.0,True)
    hatch_rect(dc,ox-12*ks,oy-220*ks,ox+12*ks,oy-95*ks,4.0,True)
    hatch_rect(dc,ox-55*ks,oy+220*ks,ox+55*ks,oy+293.75*ks,4.0,False)
    hatch_rect(dc,ox-55*ks,oy-293.75*ks,ox+55*ks,oy-220*ks,4.0,False)
    text(dc,267,274,'Разрез А-А',3.2)
    ldim(sc,ox-55*ks,oy-293.75*ks,ox+55*ks,oy-293.75*ks,ox,oy-99,c.ksLinDHorizontal,110)
    ldim(sc,ox-12*ks,oy-220*ks,ox+12*ks,oy-220*ks,ox,oy-76,c.ksLinDHorizontal,24)
    section_marker(dc,xc,yc+82,yc-82,'A')
    rows=[('Параметр','Обозн.','Значение'),('Модуль','m','12,5 мм'),('Число зубьев','z2','45'),('Делительный Ø','d2','562,5 мм'),('Ø вершин','da2','587,5 мм'),('Ø впадин','df2','532,5 мм'),('Ширина венца','b2','110 мм')]
    table(dc,25,92,[60,32,65],5.5,rows,2.30)
    text(dc,25,47,'Отверстие Ø100 H7. Паз 28×16. Неуказанные фаски 1×45°.',2.55)
    return save_drawing(app,doc,d2,OUT/'952039_Червячное_колесо_A3.cdw',9)

def draw_pulley(app):
    doc,d2,dc,sc=new_drawing(app,c.ksFormatA3,'Шкив клиноременный трехручьевой','КР.ПМ.15.03.02.87.04','1:2','СЧ20')
    xc,yc,k=105,182,0.42
    circle(dc,xc,yc,200*k,c.ksCSNormal); circle(dc,xc,yc,60*k,c.ksCSNormal); circle(dc,xc,yc,22.5*k,c.ksCSNormal)
    center_cross(dc,xc,yc,92,92)
    for a in range(0,360,60):
        aa=math.radians(a)
        r0=60*k; r1=172*k; w0=8; w1=4
        px=-math.sin(aa); py=math.cos(aa)
        p1=(xc+r0*math.cos(aa)+w0*px,yc+r0*math.sin(aa)+w0*py)
        p2=(xc+r1*math.cos(aa)+w1*px,yc+r1*math.sin(aa)+w1*py)
        p3=(xc+r1*math.cos(aa)-w1*px,yc+r1*math.sin(aa)-w1*py)
        p4=(xc+r0*math.cos(aa)-w0*px,yc+r0*math.sin(aa)-w0*py)
        poly(dc,[p1,p2,p3,p4],c.ksCSNormal,True)
    kw=7*k; ytop=yc+22.5*k
    seg(dc,xc-kw,ytop,xc-kw,ytop+4.5*k,c.ksCSNormal); seg(dc,xc+kw,ytop,xc+kw,ytop+4.5*k,c.ksCSNormal); seg(dc,xc-kw,ytop+4.5*k,xc+kw,ytop+4.5*k,c.ksCSNormal)
    text(dc,55,278,'Вид спереди',3.2)
    ddim(sc,xc,yc,200*k,20,400,half=True,text_at=225*k)
    ddim(sc,xc,yc,60*k,78,120,half=True,text_at=80*k)
    ddim(sc,xc,yc,22.5*k,140,45,half=True,text_at=55*k)
    ox,oy,ks=298,182,0.42
    seg(dc,ox-55,oy,ox+55,oy,c.ksCSAxial)
    rect(dc,ox-39*ks,oy-60*ks,ox+39*ks,oy+60*ks,c.ksCSNormal)
    seg(dc,ox-39*ks,oy-22.5*ks,ox+39*ks,oy-22.5*ks,c.ksCSNormal); seg(dc,ox-39*ks,oy+22.5*ks,ox+39*ks,oy+22.5*ks,c.ksCSNormal)
    hatch_rect(dc,ox-39*ks,oy+22.5*ks,ox+39*ks,oy+60*ks,4.0,False)
    hatch_rect(dc,ox-39*ks,oy-60*ks,ox+39*ks,oy-22.5*ks,4.0,True)
    rect(dc,ox-8*ks,oy+60*ks,ox+8*ks,oy+188*ks,c.ksCSNormal); rect(dc,ox-8*ks,oy-188*ks,ox+8*ks,oy-60*ks,c.ksCSNormal)
    hatch_rect(dc,ox-8*ks,oy+60*ks,ox+8*ks,oy+188*ks,4.2,False); hatch_rect(dc,ox-8*ks,oy-188*ks,ox+8*ks,oy-60*ks,4.2,True)
    centers=[-24,0,24]
    top=[(-39,200)]
    for cc in centers: top += [(cc-9,200),(cc,188),(cc+9,200)]
    top += [(39,200)]
    bot=[(x,-y) for x,y in top]
    for pts in (top,bot):
        poly(dc,[(ox+x*ks,oy+y*ks) for x,y in pts],c.ksCSNormal,False)
    seg(dc,ox-39*ks,oy-200*ks,ox-39*ks,oy+200*ks,c.ksCSNormal); seg(dc,ox+39*ks,oy-200*ks,ox+39*ks,oy+200*ks,c.ksCSNormal)
    text(dc,263,278,'Осевой разрез',3.2)
    ldim(sc,ox-39*ks,oy-200*ks,ox+39*ks,oy-200*ks,ox,oy-92,c.ksLinDHorizontal,78)
    ldim(sc,ox-24*ks,oy+200*ks,ox,oy+200*ks,ox-12*ks,oy+96,c.ksLinDHorizontal,24)
    ldim(sc,ox-9*ks,oy+200*ks,ox+9*ks,oy+200*ks,ox,oy+108,c.ksLinDHorizontal,18)
    ldim(sc,ox,oy+188*ks,ox,oy+200*ks,ox+24,oy+194*ks,c.ksLinDVertical,12)
    x0,y0=232,70
    text(dc,x0,y0+37,'Выносной профиль Б',3.1)
    poly(dc,[(x0,y0+25),(x0+9,y0+25),(x0+18,y0+7),(x0+24,y0+7),(x0+33,y0+25),(x0+42,y0+25)],c.ksCSNormal,False)
    text(dc,x0+48,y0+24,'b=17',2.7); text(dc,x0+48,y0+18,'h=11',2.7); text(dc,x0+48,y0+12,'α=36°',2.7); text(dc,x0+48,y0+6,'t=24',2.7)
    text(dc,25,50,'3 ручья профиля Б. Отверстие Ø45 H7. Паз 14×9×70. Неуказанная шероховатость Ra 6,3.',2.55)
    return save_drawing(app,doc,d2,OUT/'952039_Шкив_A3.cdw',6)

def draw_cover(app):
    doc,d2,dc,sc=new_drawing(app,c.ksFormatA3,'Крышка подшипника','КР.ПМ.15.03.02.87.05','1:1','СЧ20')
    xc,yc=145,155
    circle(dc,xc,yc,122.5,c.ksCSNormal); circle(dc,xc,yc,105,c.ksCSDashed); circle(dc,xc,yc,99,c.ksCSThin); circle(dc,xc,yc,47,c.ksCSNormal)
    center_cross(dc,xc,yc,135,135)
    for a in range(0,360,60):
        aa=math.radians(a); circle(dc,xc+105*math.cos(aa),yc+105*math.sin(aa),6.5,c.ksCSNormal)
    text(dc,70,282,'Вид спереди',3.2)
    ddim(sc,xc,yc,122.5,15,245,half=True,text_at=140); ddim(sc,xc,yc,99,55,198,half=True,text_at=118); ddim(sc,xc,yc,47,135,94,half=True,text_at=73); ddim(sc,xc,yc,105,70,210,half=True,text_at=112)
    ox,oy,ks=322,170,0.72
    pts=[(-8,47),(-8,99),(0,99),(0,122.5),(18,122.5),(18,47)]
    sect=pts+[(x,-y) for x,y in reversed(pts)]
    poly(dc,[(ox+x*ks,oy+y*ks) for x,y in sect],c.ksCSNormal,True)
    seg(dc,ox-20*ks,oy,ox+32*ks,oy,c.ksCSAxial)
    rect(dc,ox+4*ks,oy-55*ks,ox+12*ks,oy-47*ks,c.ksCSNormal)
    rect(dc,ox+4*ks,oy+47*ks,ox+12*ks,oy+55*ks,c.ksCSNormal)
    hatch_rect(dc,ox-8*ks,oy+47*ks,ox,oy+99*ks,3.4,False)
    hatch_rect(dc,ox-8*ks,oy-99*ks,ox,oy-47*ks,3.4,True)
    hatch_rect(dc,ox,oy+47*ks,ox+18*ks,oy+122.5*ks,3.4,True)
    hatch_rect(dc,ox,oy-122.5*ks,ox+18*ks,oy-47*ks,3.4,False)
    text(dc,285,282,'Разрез А-А, М 1:2',3.2)
    ldim(sc,ox-8*ks,oy-122.5*ks,ox+18*ks,oy-122.5*ks,ox+5*ks,oy-105,c.ksLinDHorizontal,26)
    ldim(sc,ox,oy-122.5*ks,ox+18*ks,oy-122.5*ks,ox+9*ks,oy-92,c.ksLinDHorizontal,18)
    ldim(sc,ox-8*ks,oy-99*ks,ox,oy-99*ks,ox-4*ks,oy-78,c.ksLinDHorizontal,8)
    section_marker(dc,xc,yc+132,yc-132,'A')
    text(dc,25,27,'6 отверстий Ø13 равнорасположены на Ø210 через 60°.',2.6)
    text(dc,25,21,'Центрирующий поясок Ø198. Центральное отверстие Ø94.',2.6)
    text(dc,25,15,'Фланец 18 мм; поясок 8 мм. Неуказанные фаски 1×45°.',2.6)
    return save_drawing(app,doc,d2,OUT/'952039_Крышка_A3.cdw',7)

def bearing_symbol(dc, xc, yc, bore_r, od_r, width, horizontal=True):
    if horizontal:
        x0=xc-width/2; x1=xc+width/2
        rect(dc,x0,yc-od_r,x1,yc+od_r,c.ksCSNormal)
        rect(dc,x0+3,yc-bore_r,x1-3,yc+bore_r,c.ksCSThin)
        for yy in (yc-0.65*od_r,yc+0.65*od_r):
            seg(dc,x0+5,yy-5,x1-5,yy+5,c.ksCSThin)
    else:
        y0=yc-width/2; y1=yc+width/2
        rect(dc,xc-od_r,y0,xc+od_r,y1,c.ksCSNormal)
        rect(dc,xc-bore_r,y0+3,xc+bore_r,y1-3,c.ksCSThin)
        for xx in (xc-0.65*od_r,xc+0.65*od_r):
            seg(dc,xx-5,y0+5,xx+5,y1-5,c.ksCSThin)

def draw_assembly(app):
    doc,d2,dc,sc=new_drawing(app,c.ksFormatA1,'Редуктор червячный. Сборочный чертеж','КР.ПМ.15.03.02.87.СБ','1:3','')
    text(dc,28,566,'Вид А - продольный разрез',4.0)
    ox,oy,k=260,300,0.285
    xL=ox-360*k; xR=ox+360*k; yB=oy; yT=oy+820*k
    rect(dc,xL,yB,xR,yT,c.ksCSNormal)
    rect(dc,xL+35*k,yB+30*k,xR-35*k,yT-45*k,c.ksCSThin)
    rect(dc,xL-20,yB-18,xL+75,yB,c.ksCSNormal); rect(dc,xR-75,yB-18,xR+20,yB,c.ksCSNormal)
    for xb in (xL+22,xR-22): circle(dc,xb,yB-9,5,c.ksCSNormal,axes=True)
    split=oy+610*k; seg(dc,xL,split,xR,split,c.ksCSThin)
    rect(dc,xL-6,split,xR+6,split+18,c.ksCSNormal)
    hatch_rect(dc,xL,yB,xL+12,yT,6,False); hatch_rect(dc,xR-12,yB,xR,yT,6,True)
    hatch_rect(dc,xL,yB,xR,yB+10,6,False); hatch_rect(dc,xL,split,xR,split+18,6,True)
    wcx=ox; wcy=oy+493.75*k
    for r,st in [(293.75,c.ksCSNormal),(281.25,c.ksCSDashed),(95,c.ksCSNormal),(50,c.ksCSNormal)]: circle(dc,wcx,wcy,r*k,st)
    center_cross(dc,wcx,wcy,95,95)
    circle(dc,wcx,wcy,122.5*k,c.ksCSNormal); circle(dc,wcx,wcy,105*k,c.ksCSDashed)
    hatch_rect(dc,wcx-20,wcy+50*k,wcx+20,wcy+95*k,4.5,False); hatch_rect(dc,wcx-20,wcy-95*k,wcx+20,wcy-50*k,4.5,True)
    wy=oy+150*k
    worm_xs=[-205,-125,-60,150,215,285]; worm_rs=[22.5,27.5,75,27.5,22.5]
    stepped_profile(dc,worm_xs,worm_rs,ox,wy,k,keyway=(-200,-130,4.5))
    tx0=ox-60*k; tx1=ox+150*k
    xx=tx0-4
    while xx<tx1:
        seg(dc,max(xx,tx0),wy-75*k,min(xx+12,tx1),wy+75*k,c.ksCSThin); xx+=12
    for bx in (-95,185):
        bxc=ox+bx*k
        bearing_symbol(dc,bxc,wy,55*k/2,120*k/2,31.5*k,True)
        rect(dc,bxc-22,wy-42,bxc+22,wy+42,c.ksCSNormal)
    pcx=xL-55; pr=200*k
    circle(dc,pcx,wy,pr,c.ksCSNormal); circle(dc,pcx,wy,22.5*k,c.ksCSNormal); center_cross(dc,pcx,wy,pr+8,pr+8)
    for a in range(0,360,60):
        aa=math.radians(a); seg(dc,pcx+30*k*math.cos(aa),wy+30*k*math.sin(aa),pcx+175*k*math.cos(aa),wy+175*k*math.sin(aa),c.ksCSThin)
    text(dc,pcx-24,wy-pr-12,'3 ручья Б',2.8)
    for xx0 in [xL+22,xL+62,ox-65,ox+65,xR-62,xR-22]:
        seg(dc,xx0,split-7,xx0,split+25,c.ksCSNormal); seg(dc,xx0-4,split+25,xx0+4,split+25,c.ksCSNormal)
    leader(dc,xR+32,yB+45,xR-3,yB+45,'17',3.2); seg(dc,xR-3,yB+45,xR+8,yB+55,c.ksCSNormal)
    seg(dc,xL+25,yB+48,xR-25,yB+48,c.ksCSThin); text(dc,xL+28,yB+53,'уровень масла',2.6)
    ldim(sc,xL,yB,xR,yB,(xL+xR)/2,yB-34,c.ksLinDHorizontal,720)
    ldim(sc,xR,yB,xR,yT,xR+42,(yB+yT)/2,c.ksLinDVertical,820)
    ldim(sc,wcx,wy,wcx,wcy,wcx+125,(wy+wcy)/2,c.ksLinDVertical,343.75)
    text(dc,wcx+127,(wy+wcy)/2+4,'a_w',2.7)
    # Connection/control diameters on the assembly sheet.
    ddim(sc,pcx,wy,pr,18,400,half=True,text_at=pr+18)
    ddim(sc,wcx,wcy,50*k,130,100,half=False)
    ddim(sc,wcx,wcy,122.5*k,65,245,half=True,text_at=45)
    ddim(sc,ox-95*k,wy,60*k/2,25,120,half=True,text_at=34)
    ddim(sc,ox+185*k,wy,60*k/2,155,120,half=True,text_at=34)
    for args in [
        (wcx+62,wcy+76,wcx+40,wcy+40,'1'),(ox+80,wy+38,ox+55,wy+18,'2'),
        (wcx+36,wcy-14,wcx+18,wcy,'3'),(pcx-18,wy+pr+20,pcx,wy+pr-2,'4'),
        (wcx+74,wcy+38,wcx+48,wcy+22,'5'),(xL+30,yT-15,xL+4,yT-38,'6'),
        (xR-25,split+45,xR-50,split+15,'7'),(ox-148*k,wy+35,ox-155*k,wy+12,'8'),
        (wcx+28,wcy+28,wcx+10,wcy+15,'9'),(ox-95*k-22,wy+50,ox-95*k,wy+22,'15'),
        (wcx+100,wcy-58,wcx+55,wcy-30,'16')]: leader(dc,*args)
    text(dc,28,273,'Вид Б - разрез по осям валов',4.0)
    px,py,kp=225,120,0.43
    rect(dc,px-360*kp,py-215*kp,px+360*kp,py+215*kp,c.ksCSNormal)
    rect(dc,px-325*kp,py-180*kp,px+325*kp,py+180*kp,c.ksCSThin)
    wpy=py-72
    stepped_profile(dc,worm_xs,worm_rs,px,wpy,kp*0.72)
    shaft_ys=[-220,-130,-60,60,130,220]; shaft_rs=[42.5,45,50,45,42.5]
    left=[]
    for i,r in enumerate(shaft_rs):
        y0,y1=shaft_ys[i],shaft_ys[i+1]
        if not left: left.append((-r,y0))
        left.append((-r,y1))
        if i+1<len(shaft_rs): left.append((-shaft_rs[i+1],y1))
    pts=left+[(-x,y) for x,y in reversed(left)]
    pts=[(px+x*kp*0.5,py+y*kp*0.5) for x,y in pts]
    poly(dc,pts,c.ksCSNormal,True); seg(dc,px,py-130,px,py+130,c.ksCSAxial)
    wheel_half=293.75*kp*0.42; wheel_b=110*kp*0.5
    rect(dc,px-wheel_half,py-wheel_b/2,px+wheel_half,py+wheel_b/2,c.ksCSNormal)
    rect(dc,px-95*kp*0.42,py-55*kp*0.5,px+95*kp*0.42,py+55*kp*0.5,c.ksCSNormal)
    hatch_rect(dc,px-wheel_half,py-wheel_b/2,px-95*kp*0.42,py+wheel_b/2,5.0,False)
    hatch_rect(dc,px+95*kp*0.42,py-wheel_b/2,px+wheel_half,py+wheel_b/2,5.0,True)
    for bx in (-95,185): bearing_symbol(dc,px+bx*kp*0.72,wpy,55*kp*0.72/2,120*kp*0.72/2,31.5*kp*0.72,True)
    for yy in (-105,105): bearing_symbol(dc,px,py+yy*kp*0.5,90*kp*0.5/2,190*kp*0.5/2,46.5*kp*0.5,False)
    for yy in (-215,215):
        cy=py+yy*kp*0.5; rect(dc,px-122.5*kp*0.5,cy-9,px+122.5*kp*0.5,cy+9,c.ksCSNormal)
    ppx=px-275*kp*0.72; circle(dc,ppx,wpy,200*kp*0.72,c.ksCSNormal); circle(dc,ppx,wpy,22.5*kp*0.72,c.ksCSNormal)
    for xx0 in (-300,-210,210,300):
        for yy0 in (-180,180): circle(dc,px+xx0*kp,py+yy0*kp,5,c.ksCSNormal,axes=True)
    ldim(sc,px-360*kp,py-215*kp,px+360*kp,py-215*kp,px,py-118,c.ksLinDHorizontal,720)
    ldim(sc,px+360*kp,py-215*kp,px+360*kp,py+215*kp,px+170,py,c.ksLinDVertical,430)
    leader(dc,px+80,py+35,px+25,py+5,'1'); leader(dc,px-120,wpy-45,px-80,wpy-15,'2'); leader(dc,px+45,py+100,px+12,py+65,'3')
    leader(dc,ppx-20,wpy+70,ppx,wpy+35,'4'); leader(dc,px+78,py+77,px+35,py+55,'16')
    text(dc,500,566,'Вид В - торцевой',4.0)
    ex,ey,ke=610,335,0.26
    rect(dc,ex-215*ke,ey,ex+215*ke,ey+820*ke,c.ksCSNormal)
    rect(dc,ex-180*ke,ey+30*ke,ex+180*ke,ey+775*ke,c.ksCSThin)
    ecx=ex; ecy=ey+493.75*ke
    circle(dc,ecx,ecy,122.5*ke,c.ksCSNormal); circle(dc,ecx,ecy,105*ke,c.ksCSDashed); circle(dc,ecx,ecy,50*ke,c.ksCSNormal); center_cross(dc,ecx,ecy,40,40)
    iwcy=ey+150*ke; circle(dc,ex,iwcy,60*ke,c.ksCSNormal); circle(dc,ex,iwcy,27.5*ke,c.ksCSNormal); center_cross(dc,ex,iwcy,28,28)
    rect(dc,ex-235*ke,ey-12,ex-120*ke,ey,c.ksCSNormal); rect(dc,ex+120*ke,ey-12,ex+235*ke,ey,c.ksCSNormal)
    ldim(sc,ex-215*ke,ey,ex+215*ke,ey,ex,ey-28,c.ksLinDHorizontal,430)
    ddim(sc,ecx,ecy,122.5*ke,25,245,half=True,text_at=42)
    ddim(sc,ex,iwcy,60*ke,155,120,half=True,text_at=30)
    text(dc,520,335,'Вид В показывает взаимное положение осей и крышек опор.',2.6)
    text(dc,505,282,'Узел Г - выходная опора',4.0)
    dx,dy=620,205
    rect(dc,dx-72,dy-55,dx+72,dy+55,c.ksCSThin)
    rect(dc,dx-55,dy-45,dx+55,dy+45,c.ksCSNormal)
    rect(dc,dx-42,dy-22.5,dx+42,dy+22.5,c.ksCSThin)
    hatch_rect(dc,dx-72,dy+45,dx+72,dy+55,4,False); hatch_rect(dc,dx-72,dy-55,dx+72,dy-45,4,True)
    for xoff in (-28,0,28): seg(dc,dx+xoff-5,dy-38,dx+xoff+5,dy-28,c.ksCSThin); seg(dc,dx+xoff-5,dy+28,dx+xoff+5,dy+38,c.ksCSThin)
    rect(dc,dx+55,dy-48,dx+85,dy+48,c.ksCSNormal); rect(dc,dx+48,dy-28,dx+58,dy+28,c.ksCSNormal)
    leader(dc,dx+92,dy+32,dx+62,dy+28,'5'); leader(dc,dx+92,dy+12,dx+52,dy+18,'14'); leader(dc,dx-98,dy+30,dx-35,dy+30,'16')
    text(dc,505,135,'30318: d=90; D=190; B=46,5. Крышка центрируется по Ø198.',2.7)
    text(dc,505,129,'Манжета установлена по выходному концу Ø85. Осевой зазор регулируется крышкой.',2.7)
    text(dc,505,112,'Технические требования',3.4)
    reqs=[
        '1. Перед сборкой промыть детали и смазать посадочные поверхности.',
        '2. Подшипники отрегулировать крышками; вращение валов должно быть свободным.',
        '3. Залить редукторное масло до контрольного уровня.',
        '4. Пятно контакта червячной пары проверить после регулировки.',
        '5. Неуказанные предельные отклонения - по ГОСТ 30893.1-m.'
    ]
    yy=104
    for s in reqs: text(dc,505,yy,s,2.55); yy-=5.2
    text(dc,28,44,'Позиции на чертеже соответствуют спецификации 952039_Спецификация.spw.',2.6)
    return save_drawing(app,doc,d2,OUT/'952039_Редуктор_СБ_A1.cdw',12)

def main():
    app=None
    for _ in range(60):
        app=ksapi.GetKompas()
        if app is not None: break
        time.sleep(1)
    req(app,'KOMPAS API')
    try: app.SetHideMessage(c.ksHideMessageYes)
    except Exception: pass
    log('APP',app.GetApplicationName(True)); log('BUILD',app.GetBuildNumber())
    outputs=[draw_assembly(app),draw_wheel(app),draw_worm(app),draw_shaft(app),draw_pulley(app),draw_cover(app)]
    records=[]
    for p in outputs:
        p=Path(p); pdf=p.with_suffix('.pdf')
        records.append({'cdw':p.name,'cdw_size':p.stat().st_size,'cdw_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'pdf':pdf.name,'pdf_size':pdf.stat().st_size if pdf.exists() else 0})
    (OUT/'952039_v3_manifest.json').write_text(json.dumps({'order':952039,'variant':87,'drawings':records},ensure_ascii=False,indent=2),encoding='utf-8')
    (OUT/'952039_v3.log').write_text('\n'.join(LOG)+'\nRESULT=DRAWINGS_V3_PASS\n',encoding='utf-8')
    print('RESULT=DRAWINGS_V3_PASS')

if __name__=='__main__':
    main()
