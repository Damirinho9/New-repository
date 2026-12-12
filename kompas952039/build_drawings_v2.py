from __future__ import annotations
from pathlib import Path
import glob, hashlib, math, time, zipfile
import ksapi
from constants import constants as c

ROOT=Path('native952039').resolve(); ROOT.mkdir(parents=True,exist_ok=True)
LOG=[]
def log(*a):
    s=' '.join(str(x) for x in a); print(s,flush=True); LOG.append(s)
def req(v,msg):
    if v is None or (isinstance(v,bool) and not v): raise RuntimeError(msg)
    return v

def native_gate(path):
    p=Path(path); req(p.is_file() and p.stat().st_size>1024,f'{p.name}: missing/small')
    req(zipfile.is_zipfile(p),f'{p.name}: not native KOMPAS container')
    with zipfile.ZipFile(p) as z:
        req(z.testzip() is None,f'{p.name}: CRC error'); n=set(z.namelist())
        req({'Contents','FileInfo'}<=n,f'{p.name}: core members missing')
    return p

def seg(dc,x1,y1,x2,y2,style=None):
    q=req(dc.GetLineSegments().Add(),'line'); q.SetX1(float(x1)); q.SetY1(float(y1)); q.SetX2(float(x2)); q.SetY2(float(y2)); q.SetStyle(c.ksCSNormal if style is None else style); req(q.Update(),'line update'); return q

def circle(dc,xc,yc,r,style=None,axes=False):
    q=req(dc.GetCircles().Add(),'circle'); q.SetXc(float(xc)); q.SetYc(float(yc)); q.SetRadius(float(r)); q.SetStyle(c.ksCSNormal if style is None else style); req(q.Update(),'circle update')
    if axes:
        seg(dc,xc-r-5,yc,xc+r+5,yc,c.ksCSAxial); seg(dc,xc,yc-r-5,xc,yc+r+5,c.ksCSAxial)
    return q

def text(dc,x,y,s,height=3.5):
    t=req(dc.GetDrawingTexts().Add(),'drawing text'); t.SetX(float(x)); t.SetY(float(y)); item=req(ksapi.IText(t).Add().Add(),'text item'); item.SetStr(str(s)); ksapi.ITextFont(item).SetHeight(float(height)); req(t.Update(),'text update'); return t

def set_nominal(dim,value):
    if value is None: return
    ksapi.IDimensionText(dim).SetNominalValue(float(value))

def ldim(sc,x1,y1,x2,y2,x3,y3,orient,nominal=None,prefix=None,under=None):
    ld=req(sc.GetLineDimensions().Add(),'line dimension'); ld.SetX1(float(x1)); ld.SetY1(float(y1)); ld.SetX2(float(x2)); ld.SetY2(float(y2)); ld.SetX3(float(x3)); ld.SetY3(float(y3)); ld.SetOrientation(orient)
    set_nominal(ld,nominal); dt=ksapi.IDimensionText(ld)
    if prefix:
        try: dt.GetPrefix().SetStr(prefix)
        except Exception: pass
    if under:
        try: dt.GetTextUnder().SetStr(under)
        except Exception: pass
    req(ld.Update(),'line dimension update'); return ld

def ddim(sc,xc,yc,r,ang=0,nominal=None,prefix=None,half=False,text_at=None):
    dd=req(sc.GetDiametralDimensions().Add(),'diametral dimension'); dd.SetXc(float(xc)); dd.SetYc(float(yc)); dd.SetRadius(float(r)); dd.SetAngle(float(ang)); dd.SetDimensionType(bool(half)); set_nominal(dd,nominal)
    if prefix:
        try: ksapi.IDimensionText(dd).GetPrefix().SetStr(prefix)
        except Exception: pass
    if text_at is not None:
        try:
            pr=ksapi.IDimensionParams(dd); pr.SetTextType(c.ksDimTManual); pr.SetTextPos(int(round(text_at)))
        except Exception: pass
    req(dd.Update(),'diametral dimension update'); return dd

def note_block(dc,x,y,lines,height=3.2,step=4.7,title=None):
    yy=float(y)
    if title: text(dc,x,yy,title,height+0.4); yy-=step+1
    for s in lines: text(dc,x,yy,s,height); yy-=step
    return yy

def sheet_setup(doc,fmt,title,designation,scale_text,material=''):
    try: doc.SetAuthor('')
    except Exception: pass
    sh=req(doc.GetLayoutSheets().GetItem(0),'sheet')
    candidates=['/opt/ascon/kompas3d-v25/Sys/GRAPHIC_2023.LYT','/opt/ascon/kompas3d-v25/Sys/Graphic_2023.lyt']+glob.glob('/opt/ascon/kompas3d-v25/Sys/*GRAPHIC*.LYT')
    lyt=next((p for p in candidates if Path(p).is_file()),None)
    if lyt: sh.SetLayoutLibraryFileName(lyt); sh.SetLayoutStyleNumber(1)
    f=req(sh.GetFormat(),'format'); f.SetFormat(fmt); f.SetVerticalOrientation(False); req(sh.Update(),'sheet update')
    st=req(sh.GetStamp(),'stamp')
    vals={1:title,2:designation,3:material,6:scale_text,8:'1',9:'АГТУ\nКафедра общеинженерных дисциплин и наземного транспорта',130:'2026',131:'2026'}
    for cell,val in vals.items():
        if val:
            try: st.GetText(cell).SetStr(val)
            except Exception as e: log('STAMP_WARN',cell,repr(e))
    try: st.Update()
    except Exception as e: log('STAMP_UPDATE_WARN',repr(e))

def new_drawing(app,fmt,title,designation,scale_text,material=''):
    docs=req(app.GetDocuments(),'documents'); doc=docs.AddWithDefaultSettings(c.ksDocumentDrawing,True)
    if doc is None: doc=docs.Add(c.ksDocumentDrawing,True)
    doc=req(doc,'new drawing'); sheet_setup(doc,fmt,title,designation,scale_text,material)
    d2=req(ksapi.IKompasDocument2D(doc),'I2D'); view=req(d2.GetViewsAndLayersManager().GetViews().GetActiveView(),'active view'); dc=req(ksapi.IDrawingContainer(view),'dc'); sc=req(ksapi.ISymbols2DContainer(view),'sc')
    return doc,d2,dc,sc

def save_drawing(app,doc,d2,path,min_dims=4):
    req(d2.RebuildDocument(),f'{Path(path).name}: rebuild'); p=Path(path).resolve(); p.unlink(missing_ok=True); req(doc.SaveAs(str(p)),f'save {p.name}'); native_gate(p); log('SAVED_V2',p.name,p.stat().st_size,hashlib.sha256(p.read_bytes()).hexdigest())
    try: doc.Close(c.kdDoNotSaveChanges)
    except Exception: pass
    docs=req(app.GetDocuments(),'documents'); chk=req(docs.Open(str(p),True,False),f'reopen {p.name}'); d2c=req(ksapi.IKompasDocument2D(chk),'reopen I2D'); req(d2c.RebuildDocument(),f'{p.name}: rebuild reopened'); vv=req(d2c.GetViewsAndLayersManager().GetViews(),'views'); dims=0
    for i in range(vv.GetCount()):
        v=ksapi.IView(vv.GetItem(i)); sc=ksapi.ISymbols2DContainer(v); dims+=sc.GetLineDimensions().GetCount()+sc.GetDiametralDimensions().GetCount()+sc.GetRadialDimensions().GetCount()+sc.GetAngleDimensions().GetCount()
    log('DIMENSION_COUNT',p.name,dims); req(dims>=min_dims,f'{p.name}: too few dimensions ({dims})')
    try: chk.Close(c.kdDoNotSaveChanges)
    except Exception: pass
    conv=req(app.GetConverterByPath('/opt/ascon/kompas3d-v25/Bin/libPdf2d.so'),'PDF converter'); pdf=p.with_suffix('.pdf'); pdf.unlink(missing_ok=True); rc=conv.Convert(str(p),str(pdf),0,False); req(rc and pdf.is_file() and pdf.stat().st_size>2000,f'{p.name}: PDF export'); log('PDF_V2',pdf.name,pdf.stat().st_size)
    return p

class SV:
    def __init__(self,dc,sc,ox,oy,k): self.dc=dc; self.sc=sc; self.ox=ox; self.oy=oy; self.k=k
    def pt(self,x,y): return self.ox+x*self.k,self.oy+y*self.k
    def line(self,x1,y1,x2,y2,style=None):
        a=self.pt(x1,y1); b=self.pt(x2,y2); return seg(self.dc,*a,*b,style)
    def circ(self,xc,yc,r,style=None,axes=False):
        c0=self.pt(xc,yc); return circle(self.dc,c0[0],c0[1],r*self.k,style,axes)
    def ld(self,x1,y1,x2,y2,x3,y3,orient,nominal=None,prefix=None):
        a=self.pt(x1,y1); b=self.pt(x2,y2); c0=self.pt(x3,y3); return ldim(self.sc,*a,*b,*c0,orient,nominal,prefix)
    def dd(self,xc,yc,r,ang=0,nominal=None,prefix=None,half=False,text_at=None):
        c0=self.pt(xc,yc); return ddim(self.sc,c0[0],c0[1],r*self.k,ang,nominal,prefix,half,None if text_at is None else text_at*self.k)
    def tx(self,x,y,s,h=3.5):
        a=self.pt(x,y); return text(self.dc,a[0],a[1],s,h)

def outline_step(v,xs,rs):
    top=[]
    for i,r in enumerate(rs):
        x0,x1=xs[i],xs[i+1]
        if not top: top.append((x0,r))
        top.append((x1,r))
        if i+1<len(rs): top.append((x1,rs[i+1]))
    pts=top+[(x,-y) for x,y in reversed(top)]
    for a,b in zip(pts,pts[1:]+pts[:1]): v.line(a[0],a[1],b[0],b[1])
    v.line(xs[0]-12,0,xs[-1]+12,0,c.ksCSAxial)

def draw_worm(app):
    doc,d2,dc,sc=new_drawing(app,c.ksFormatA3,'Червяк','КР.ПМ.15.03.02.87.02','1:3','Сталь 45 ГОСТ 1050-2013')
    note_block(dc,250,280,['z1 = 2; m = 12,5 мм; q = 10','d1 = 125 мм; da1 = 150 мм; df1 = 95 мм','Шпоночный паз 14x9x70','Фаски 1x45°; галтели R3...5','Неуказанная шероховатость Ra 6,3'],3.1,4.6,'Технические данные')
    v=SV(dc,sc,125,165,0.34); xs=[-205,-125,-60,150,215,285]; rs=[22.5,27.5,75,27.5,22.5]; outline_step(v,xs,rs)
    v.line(-60,62.5,150,62.5,c.ksCSDashed); v.line(-60,-62.5,150,-62.5,c.ksCSDashed); v.line(-60,47.5,150,47.5,c.ksCSThin); v.line(-60,-47.5,150,-47.5,c.ksCSThin)
    for xx in range(-52,151,18): v.line(xx,-75,min(xx+18,150),75,c.ksCSThin)
    vals=[80,65,210,65,70]
    for i,(a,b) in enumerate(zip(xs,xs[1:])): v.ld(a,0,b,0,(a+b)/2,-100-15*(i%2),c.ksLinDHorizontal,vals[i])
    v.ld(xs[0],0,xs[-1],0,40,-145,c.ksLinDHorizontal,490); v.ld(-165,-22.5,-165,22.5,-235,0,c.ksLinDVertical,45,prefix='Ø'); v.ld(-92,-27.5,-92,27.5,-132,0,c.ksLinDVertical,55,prefix='Ø'); v.ld(45,-75,45,75,175,0,c.ksLinDVertical,150,prefix='Ø')
    e=SV(dc,sc,335,165,1.0); e.circ(0,0,22.5,axes=True); e.line(-7,22.5,-7,18); e.line(7,22.5,7,18); e.line(-7,18,7,18); e.dd(0,0,22.5,35,45); e.ld(-7,18,7,18,0,30,c.ksLinDHorizontal,14)
    return save_drawing(app,doc,d2,ROOT/'952039_Червяк_A3.cdw',8)

def draw_shaft(app):
    doc,d2,dc,sc=new_drawing(app,c.ksFormatA3,'Вал выходной','КР.ПМ.15.03.02.87.03','1:3','Сталь 45 ГОСТ 1050-2013')
    note_block(dc,250,280,['Посадка колеса Ø100 k6','Подшипниковые шейки Ø90 k6','Выходные концы Ø85','Шпоночный паз 28x16, рабочая длина 110 мм','Галтели R3...5; Ra посадочных шеек 1,6'],3.1,4.6,'Технические данные')
    v=SV(dc,sc,125,165,0.36); xs=[-220,-130,-60,60,130,220]; rs=[42.5,45,50,45,42.5]; outline_step(v,xs,rs); v.line(-55,50,-55,42); v.line(55,50,55,42); v.line(-55,42,55,42)
    vals=[90,70,120,70,90]
    for i,(a,b) in enumerate(zip(xs,xs[1:])): v.ld(a,0,b,0,(a+b)/2,-72-16*(i%2),c.ksLinDHorizontal,vals[i])
    v.ld(xs[0],0,xs[-1],0,0,-125,c.ksLinDHorizontal,440); v.ld(-175,-42.5,-175,42.5,-230,0,c.ksLinDVertical,85,prefix='Ø'); v.ld(-95,-45,-95,45,-138,0,c.ksLinDVertical,90,prefix='Ø'); v.ld(0,-50,0,50,85,0,c.ksLinDVertical,100,prefix='Ø'); v.ld(-55,50,55,50,0,73,c.ksLinDHorizontal,110)
    e=SV(dc,sc,335,165,0.8); e.circ(0,0,50,axes=True); e.line(-14,50,-14,42); e.line(14,50,14,42); e.line(-14,42,14,42); e.dd(0,0,50,35,100); e.ld(-14,42,14,42,0,67,c.ksLinDHorizontal,28)
    return save_drawing(app,doc,d2,ROOT/'952039_Вал_A3.cdw',8)

def draw_wheel(app):
    doc,d2,dc,sc=new_drawing(app,c.ksFormatA3,'Колесо червячное','КР.ПМ.15.03.02.87.01','1:3','Венец БрА9Ж3Л; ступица Сталь 45')
    note_block(dc,245,286,['m = 12,5 мм; z2 = 45; q = 10','d2 = 562,5 мм; da2 = 587,5 мм; df2 = 532,5 мм','Отверстие Ø100 H7','Шпоночный паз 28x16','Неуказанная шероховатость Ra 6,3'],3.0,4.4,'Технические данные')
    v=SV(dc,sc,120,155,0.32); v.circ(0,0,293.75,axes=True); v.circ(0,0,281.25,c.ksCSDashed); v.circ(0,0,266.25,c.ksCSThin); v.circ(0,0,245); v.circ(0,0,220); v.circ(0,0,95); v.circ(0,0,50); v.line(-14,50,-14,58); v.line(14,50,14,58); v.line(-14,58,14,58)
    v.dd(0,0,293.75,15,587.5,half=True,text_at=330); v.dd(0,0,281.25,55,562.5,half=True,text_at=320); v.dd(0,0,266.25,95,532.5,half=True,text_at=305); v.dd(0,0,50,145,100,half=True,text_at=90); v.ld(-14,58,14,58,0,82,c.ksLinDHorizontal,28)
    s=SV(dc,sc,325,175,0.32)
    for x0,x1,r in [(-55,55,95),(-12,12,245),(-55,55,293.75)]: s.line(x0,-r,x1,-r); s.line(x1,-r,x1,r); s.line(x1,r,x0,r); s.line(x0,r,x0,-r)
    s.line(-70,0,70,0,c.ksCSAxial); s.ld(-55,-293.75,55,-293.75,0,-340,c.ksLinDHorizontal,110); s.ld(-12,-245,12,-245,0,-285,c.ksLinDHorizontal,24)
    return save_drawing(app,doc,d2,ROOT/'952039_Червячное_колесо_A3.cdw',7)

def draw_pulley(app):
    doc,d2,dc,sc=new_drawing(app,c.ksFormatA3,'Шкив клиноременный','КР.ПМ.15.03.02.87.04','1:2','СЧ20')
    note_block(dc,245,286,['Расчетный диаметр 400 мм','3 ручья под ремень сечения Б','Профиль ремня 17x11 мм; угол канавки 36°','Отверстие Ø45 H7; шпоночный паз 14x9x70','Неуказанная шероховатость Ra 6,3'],3.0,4.4,'Технические данные')
    v=SV(dc,sc,120,155,0.47); v.circ(0,0,200,axes=True); v.circ(0,0,60); v.circ(0,0,22.5)
    for a in range(0,360,60):
        aa=math.radians(a); v.line(60*math.cos(aa),60*math.sin(aa),180*math.cos(aa),180*math.sin(aa),c.ksCSThin)
    v.line(-7,22.5,-7,28); v.line(7,22.5,7,28); v.line(-7,28,7,28); v.dd(0,0,200,18,400,half=True,text_at=230); v.dd(0,0,22.5,135,45,half=True,text_at=55); v.dd(0,0,60,80,120,half=True,text_at=85)
    s=SV(dc,sc,325,155,0.47); centers=[-24,0,24]; top=[(-39,200)]
    for cc in centers: top += [(cc-9,200),(cc,188),(cc+9,200)]
    top += [(39,200)]; bot=[(x,-y) for x,y in top]
    for pts in (top,bot):
        for a,b in zip(pts,pts[1:]): s.line(a[0],a[1],b[0],b[1])
    s.line(-39,-200,-39,200); s.line(39,-200,39,200); s.line(-55,0,55,0,c.ksCSAxial); s.ld(-39,-200,39,-200,0,-160,c.ksLinDHorizontal,78); s.ld(-24,200,0,200,-12,235,c.ksLinDHorizontal,24); s.ld(-9,200,9,200,0,270,c.ksLinDHorizontal,18)
    return save_drawing(app,doc,d2,ROOT/'952039_Шкив_A3.cdw',6)

def draw_cover(app):
    doc,d2,dc,sc=new_drawing(app,c.ksFormatA3,'Крышка подшипника','КР.ПМ.15.03.02.87.05','1:1','СЧ20')
    note_block(dc,245,286,['Наружный диаметр Ø245','Центрирующий поясок Ø198','Отверстие под вал Ø94','6 отв. Ø13 равнорасп. на Ø210','Фланец 18 мм; поясок 8 мм','Неуказанная шероховатость Ra 6,3'],3.0,4.3,'Технические данные')
    v=SV(dc,sc,120,155,0.78); v.circ(0,0,122.5,axes=True); v.circ(0,0,99); v.circ(0,0,47); v.circ(0,0,105,c.ksCSDashed)
    for a in range(0,360,60):
        aa=math.radians(a); v.circ(105*math.cos(aa),105*math.sin(aa),6.5)
    v.dd(0,0,122.5,15,245,half=True,text_at=140); v.dd(0,0,99,50,198,half=True,text_at=120); v.dd(0,0,47,135,94,half=True,text_at=75); v.dd(0,0,105,95,210,prefix='Болт. окр. ',half=True,text_at=120); v.dd(0,105,6.5,0,13,prefix='6 отв. ',half=True,text_at=35)
    s=SV(dc,sc,330,175,0.78); pts=[(-8,47),(-8,99),(0,99),(0,122.5),(18,122.5),(18,47)]; poly=pts+[(x,-y) for x,y in reversed(pts)]
    for a,b in zip(poly,poly[1:]+poly[:1]): s.line(a[0],a[1],b[0],b[1])
    s.line(-20,0,30,0,c.ksCSAxial); s.ld(-8,-122.5,18,-122.5,5,-135,c.ksLinDHorizontal,26); s.ld(0,-122.5,18,-122.5,9,-105,c.ksLinDHorizontal,18); s.ld(-8,-99,0,-99,-4,-75,c.ksLinDHorizontal,8)
    return save_drawing(app,doc,d2,ROOT/'952039_Крышка_A3.cdw',7)

def draw_assembly(app):
    doc,d2,dc,sc=new_drawing(app,c.ksFormatA1,'Редуктор червячный. Сборочный чертеж','КР.ПМ.15.03.02.87.СБ','1:2','')
    note_block(dc,18,570,['1  Колесо червячное','2  Вал-червяк','3  Вал выходной','4  Шкив ведомый','5  Крышка подшипника','6  Корпус редуктора','7  Крышка корпуса','8  Шпонка 14x9x70','9  Шпонка 28x16x125'],2.8,4.4,'Поз.  Наименование')
    note_block(dc,185,570,['12 Болт М12','13 Манжета входного вала','14 Манжета выходного вала','15 Подшипник 30311 - 2 шт.','16 Подшипник 30318 - 2 шт.','17 Пробка резьбовая','18 Шайба 12','21 Масло редукторное','22 Прокладка разъема корпуса'],2.8,4.4,'Продолжение позиций')
    note_block(dc,535,570,['1. Перед сборкой промыть детали и смазать посадочные поверхности.','2. Осевой зазор подшипников отрегулировать крышками.','3. Залить масло до контрольного уровня.','4. Неуказанные предельные отклонения - по ГОСТ 30893.1-m.','5. После сборки проверить плавность вращения валов.'],3.0,5.0,'Технические требования')
    v=SV(dc,sc,240,70,0.5); H=865.0; v.line(-360,0,360,0); v.line(360,0,360,H); v.line(360,H,-360,H); v.line(-360,H,-360,0); v.line(-360,820,360,820,c.ksCSThin)
    xs=[-205,-125,-60,150,215,285]; rs=[22.5,27.5,75,27.5,22.5]
    for i,r in enumerate(rs):
        x0,x1=xs[i],xs[i+1]
        v.line(x0,150+r,x1,150+r); v.line(x0,150-r,x1,150-r)
        if i==0:
            v.line(x0,150-r,x0,150+r)
        if i+1 < len(rs):
            rn=rs[i+1]
            v.line(x1,150+r,x1,150+rn)
            v.line(x1,150-r,x1,150-rn)
        else:
            v.line(x1,150-r,x1,150+r)
    v.line(-225,150,305,150,c.ksCSAxial); v.circ(0,493.75,293.75); v.circ(0,493.75,95); v.circ(0,493.75,50); v.line(-315,493.75,315,493.75,c.ksCSAxial); v.line(0,180,0,807,c.ksCSAxial)
    for xx in (-95,185): v.line(xx-15.75,90,xx+15.75,90); v.line(xx+15.75,90,xx+15.75,210); v.line(xx+15.75,210,xx-15.75,210); v.line(xx-15.75,210,xx-15.75,90)
    v.line(-300,-50,-222,-50); v.line(-222,-50,-222,350); v.line(-222,350,-300,350); v.line(-300,350,-300,-50)
    v.ld(-360,0,360,0,0,-55,c.ksLinDHorizontal,720); v.ld(360,0,360,H,410,H/2,c.ksLinDVertical,865); v.ld(0,150,0,493.75,335,(150+493.75)/2,c.ksLinDVertical,343.75); v.ld(-360,0,-360,150,-400,75,c.ksLinDVertical,150)
    # Position numbers are synchronized with the actual KOMPAS SPW sort order.
    v.tx(-320,780,'6',8); v.tx(230,150,'2',8); v.tx(230,690,'1',8); v.tx(30,493.75,'3',8); v.tx(-285,330,'4',8); v.tx(-120,230,'5',8)
    s=SV(dc,sc,660,70,0.5); s.line(-215,0,215,0); s.line(215,0,215,H); s.line(215,H,-215,H); s.line(-215,H,-215,0); s.line(-215,820,215,820,c.ksCSThin); s.circ(0,150,75,axes=True)
    for y0,y1,r in [(-220,220,42.5),(-130,130,45),(-60,60,50),(-55,55,95),(-12,12,245),(-55,55,293.75)]: s.line(y0,493.75-r,y1,493.75-r); s.line(y1,493.75-r,y1,493.75+r); s.line(y1,493.75+r,y0,493.75+r); s.line(y0,493.75+r,y0,493.75-r)
    s.line(-235,493.75,235,493.75,c.ksCSAxial); s.ld(-215,0,215,0,0,-55,c.ksLinDHorizontal,430); s.ld(-220,493.75,220,493.75,0,835,c.ksLinDHorizontal,440); s.ld(-55,200,55,200,0,165,c.ksLinDHorizontal,110)
    return save_drawing(app,doc,d2,ROOT/'952039_Редуктор_СБ_A1.cdw',7)

def main():
    app=None
    for _ in range(60):
        app=ksapi.GetKompas()
        if app is not None: break
        time.sleep(1)
    req(app,'KOMPAS API'); log('APP',app.GetApplicationName(True)); log('BUILD',app.GetBuildNumber())
    try: app.SetHideMessage(c.ksHideMessageYes)
    except Exception: pass
    out=[draw_wheel(app),draw_worm(app),draw_shaft(app),draw_pulley(app),draw_cover(app),draw_assembly(app)]
    (ROOT/'952039_v2_drawings.log').write_text('\n'.join(LOG)+'\nRESULT=DRAWINGS_V2_PASS\n',encoding='utf-8'); print('RESULT=DRAWINGS_V2_PASS')
    for p in out: print(p)
if __name__=='__main__': main()
