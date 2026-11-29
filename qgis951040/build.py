import os, sys, math, json, subprocess, urllib.request, shutil, tempfile
from pathlib import Path
import numpy as np
import cv2
from osgeo import gdal, osr
from qgis.core import *
from qgis.PyQt.QtCore import QVariant, Qt
from qgis.PyQt.QtGui import QColor, QFont

root=Path(__file__).resolve().parent
out=root/'output'
out.mkdir(exist_ok=True)
data=out/'data'; data.mkdir(exist_ok=True)
pdf=root/'reference.pdf'
if not pdf.exists():
    req=urllib.request.Request('https://studlance.ru/orders/951040/576013bd9ba57a2354981e9b265df66f.pdf',headers={'User-Agent':'Mozilla/5.0'})
    with urllib.request.urlopen(req,timeout=30) as r: pdf.write_bytes(r.read())
assert pdf.read_bytes()[:4]==b'%PDF', 'Reference is not a PDF'
subprocess.run(['pdfimages','-j',str(pdf),str(root/'ref')],check=True)
img=cv2.imread(str(root/'ref-000.jpg')); assert img is not None
s=img.shape[1]/768
a,b,c,d=[round(v*s) for v in [78,70,690,617]]
im=img[b:d,a:c].copy(); h,w=im.shape[:2]
# Trace continuous blue polygon from source, fill holes from points and text.
rgb=cv2.cvtColor(im,cv2.COLOR_BGR2RGB).astype(np.int16)
m=((abs(rgb[:,:,0]-163)<20)&(abs(rgb[:,:,1]-188)<20)&(abs(rgb[:,:,2]-217)<20)).astype(np.uint8)*255
m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((9,9),np.uint8))
cnts,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
lake=max(cnts,key=cv2.contourArea)
assert cv2.contourArea(lake)>w*h*.1
lake=cv2.approxPolyDP(lake,1.3,True).reshape(-1,2)
def px(x,y): return (x*s-a,y*s-b)
zone=[(219,224),(225,205),(243,188),(259,177),(273,174),(289,161),(306,155),(328,154),(348,160),(366,166),(383,170),(408,184),(431,197),(450,208),(467,218),(478,236),(496,242),(511,252),(522,271),(540,292),(547,316),(544,339),(536,357),(523,379),(523,397),(528,421),(523,445),(515,467),(500,489),(480,506),(459,518),(438,525),(409,528),(380,525),(357,517),(339,501),(329,488),(323,467),(308,453),(290,437),(277,415),(268,398),(259,375),(255,350),(251,331),(240,309),(235,288),(239,277),(229,259),(222,241),(219,224)]
zone=np.array([px(*p) for p in zone])
points=[px(416,449),px(420,268),px(304,274)]
# Clean raster: underlying water was covered in original, so leave it transparent.
mask=np.zeros((h,w),np.uint8)
cv2.fillPoly(mask,[lake.astype(np.int32)],255)
alpha=255-cv2.erode(mask,np.ones((5,5),np.uint8))
# Remove magenta thematic stroke and the small text outside the lake by local inpainting.
r,g,bl=rgb[:,:,0],rgb[:,:,1],rgb[:,:,2]
pink=((r>150)&(r-g>35)&(bl-g>12)&(r-bl>10)).astype(np.uint8)*255
corr=np.zeros((h,w),np.uint8); cv2.polylines(corr,[zone.astype(np.int32)],True,255,round(18*s))
pink=cv2.bitwise_and(pink,corr)
pink=cv2.dilate(pink,np.ones((7,7),np.uint8))
im=cv2.inpaint(im,pink,5,cv2.INPAINT_TELEA)
# Remove source label where it extends onto the bank.
lab=np.zeros((h,w),np.uint8)
cv2.rectangle(lab,tuple(map(int,px(428,248))),tuple(map(int,px(490,265))),255,-1)
hsv=cv2.cvtColor(im,cv2.COLOR_BGR2HSV)
purple=((hsv[:,:,0]>115)&(hsv[:,:,0]<170)&(hsv[:,:,1]>45)).astype(np.uint8)*255
txt=cv2.dilate(cv2.bitwise_and(lab,purple),np.ones((7,7),np.uint8))
im=cv2.inpaint(im,txt,5,cv2.INPAINT_TELEA)
# Source scale label is covered by the new scale label in layout.
cv2.rectangle(alpha,tuple(map(int,px(619,585))),tuple(map(int,px(689,616))),0,-1)
app=QgsApplication([],False); app.initQgis()
pr=QgsProject.instance()
crs=QgsCoordinateReferenceSystem('EPSG:32643'); pr.setCrs(crs)
wgs=QgsCoordinateReferenceSystem('EPSG:4326')
trans=QgsCoordinateTransform(wgs,crs,pr); back=QgsCoordinateTransform(crs,wgs,pr)
center=trans.transform(QgsPointXY(76.577183,60.950251))
mom=cv2.moments(lake.astype(np.float32))
cx,cy=mom['m10']/mom['m00'],mom['m01']/mom['m00']
mm_w=(c-a)/img.shape[1]*210
mpp=mm_w*8/w
# Approximate placement by published center and printed scale. No surveyed control points.
x0=center.x()-cx*mpp; y0=center.y()+cy*mpp
def xy(p): return QgsPointXY(x0+p[0]*mpp,y0-p[1]*mpp)
tif=data/'reference_background.tif'
ds=gdal.GetDriverByName('GTiff').Create(str(tif),w,h,4,gdal.GDT_Byte,options=['COMPRESS=DEFLATE','TILED=YES'])
ds.SetGeoTransform([x0,mpp,0,y0,0,-mpp]); sr=osr.SpatialReference(); sr.ImportFromEPSG(32643); ds.SetProjection(sr.ExportToWkt())
for k,band in enumerate([im[:,:,2],im[:,:,1],im[:,:,0],alpha],1):
    ds.GetRasterBand(k).WriteArray(band)
    ds.GetRasterBand(k).SetColorInterpretation([gdal.GCI_RedBand,gdal.GCI_GreenBand,gdal.GCI_BlueBand,gdal.GCI_AlphaBand][k-1])
ds=None
gpkg=data/'komsomolskoe.gpkg'
if gpkg.exists(): gpkg.unlink()
def vector(typ,name,table,features,fields):
    v=QgsVectorLayer(typ+'?crs=EPSG:32643',name,'memory')
    prov=v.dataProvider(); prov.addAttributes(fields); v.updateFields()
    for geom,attrs in features:
        f=QgsFeature(v.fields()); f.setGeometry(geom); f.setAttributes(attrs); assert prov.addFeatures([f])[0]
    opt=QgsVectorFileWriter.SaveVectorOptions(); opt.driverName='GPKG'; opt.layerName=table; opt.fileEncoding='UTF-8'
    if gpkg.exists(): opt.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer
    res=QgsVectorFileWriter.writeAsVectorFormatV3(v,str(gpkg),pr.transformContext(),opt)
    assert res[0]==QgsVectorFileWriter.NoError,res
    vv=QgsVectorLayer(str(gpkg)+'|layername='+table,name,'ogr'); assert vv.isValid()
    return vv
def polygon(arr):
    pts=[xy(p) for p in arr]; return QgsGeometry.fromPolygonXY([pts+[pts[0]]])
src='Оцифровка предоставленного образца; координаты ориентировочные'
fields=[QgsField('name',QVariant.String),QgsField('source',QVariant.String)]
water=vector('Polygon','Комсомольское озеро','lake',[(polygon(lake),['Комсомольское озеро',src])],fields)
zonegeom=QgsGeometry.fromPolylineXY([xy(p) for p in zone])
border=vector('LineString','Водоохранная зона (по образцу)','zone',[(zonegeom,['Водоохранная зона (по образцу)',src+'; не официальная граница'])],fields)
pf=[QgsField('id',QVariant.Int),QgsField('name',QVariant.String),QgsField('longitude',QVariant.Double),QgsField('latitude',QVariant.Double),QgsField('source',QVariant.String)]
fs=[]
for i,p in enumerate(points,1):
    pt=xy(p); ll=back.transform(pt)
    fs.append((QgsGeometry.fromPointXY(pt),[i,'Точка №'+str(i),ll.x(),ll.y(),src]))
samples=vector('Point','Точки отбора проб','samples',fs,pf)
water.renderer().setSymbol(QgsFillSymbol.createSimple({'color':'163,188,217,255','outline_color':'91,131,170,255','outline_width':'0.18'}))
border.renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':'232,75,147,255','line_width':'0.65','line_style':'dash','capstyle':'flat','joinstyle':'round'}))
samples.renderer().setSymbol(QgsMarkerSymbol.createSimple({'name':'circle','color':'144,76,155,255','outline_color':'108,49,125,255','outline_width':'0.25','size':'3.9'}))
pal=QgsPalLayerSettings(); pal.fieldName='name'; pal.placement=Qgis.LabelPlacement.OrderedPositionsAroundPoint
fmt=QgsTextFormat(); font=QFont('DejaVu Sans',10); font.setItalic(True); fmt.setFont(font); fmt.setSize(10); fmt.setColor(QColor('#63237b')); pal.setFormat(fmt); pal.dist=2.0
samples.setLabeling(QgsVectorLayerSimpleLabeling(pal)); samples.setLabelsEnabled(True)
bg=QgsRasterLayer(str(tif),'Подложка из образца'); assert bg.isValid()
for v in [bg,water,border,samples]: pr.addMapLayer(v)
extent=QgsRectangle(x0,y0-h*mpp,x0+w*mpp,y0)
pr.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(extent,crs))
pr.setFilePathStorage(Qgis.FilePathType.Relative)
layout=QgsPrintLayout(pr); layout.initializeDefaults(); layout.setName('Карта Комсомольского озера')
layout.pageCollection().pages()[0].setPageSize('A4',QgsLayoutItemPage.Portrait)
layout.renderContext().setDpi(300)
def place(item,x,y,ww,hh):
    layout.addLayoutItem(item); item.attemptMove(QgsLayoutPoint(x,y)); item.attemptResize(QgsLayoutSize(ww,hh))
frame=QgsLayoutItemShape(layout); frame.setShapeType(QgsLayoutItemShape.Rectangle); frame.setSymbol(QgsFillSymbol.createSimple({'color':'255,255,255,0','outline_color':'0,0,0,255','outline_width':'0.28'})); place(frame,10.3,7.7,189.4,201)
mp=QgsLayoutItemMap(layout); place(mp,21.2,18.9,mm_w,mm_w*h/w); mp.setCrs(crs); mp.setLayers([samples,border,water,bg]); mp.setKeepLayerSet(True); mp.zoomToExtent(extent); mp.setScale(8000); mp.setFrameEnabled(True); mp.setFrameStrokeWidth(QgsLayoutMeasurement(.28))
def label(txt,x,y,ww,hh,sz=10):
    ob=QgsLayoutItemLabel(layout); ob.setText(txt); ob.setFont(QFont('DejaVu Sans',sz)); ob.setMargin(0); place(ob,x,y,ww,hh); return ob
scale=QgsLayoutItemScaleBar(layout); scale.setStyle('Numeric'); scale.setLinkedMap(mp); nf=QgsBasicNumericFormat(); nf.setShowThousandsSeparator(True); nf.setThousandsSeparator(' '); nf.setNumberDecimalPlaces(0); scale.setNumericFormat(nf); scale.setFont(QFont('DejaVu Sans',10)); scale.setBackgroundEnabled(True); scale.setBackgroundColor(QColor('white')); scale.setFrameEnabled(True); place(scale,169,160.3,18.4,7.5)
legend=QgsLayoutItemLegend(layout); legend.setTitle('Условные обозначения'); legend.setAutoUpdateModel(False); lr=legend.model().rootGroup(); lr.removeAllChildren()
for v in [water,samples,border]: lr.addLayer(v)
legend.setStyleFont(QgsLegendStyle.Title,QFont('DejaVu Sans',14)); legend.setStyleFont(QgsLegendStyle.Subgroup,QFont('DejaVu Sans',10)); legend.setStyleFont(QgsLegendStyle.SymbolLabel,QFont('DejaVu Sans',10)); legend.setSymbolWidth(7.5); legend.setSymbolHeight(4); legend.setBoxSpace(0); place(legend,23,170.5,135,29)
label('Точки и граница зоны восстановлены по образцу. Геопривязка ориентировочная.',23,200,163,6,7)
pr.layoutManager().addLayout(layout)
project=out/'Комсомольское_озеро.qgz'; pr.setFileName(str(project)); assert pr.write()
pdfout=out/'Комсомольское_озеро.pdf'
exp=QgsLayoutExporter(layout); settings=QgsLayoutExporter.PdfExportSettings(); settings.dpi=300
assert exp.exportToPdf(str(pdfout),settings)==QgsLayoutExporter.Success
(out/'Источники_данных.txt').write_text('Подложка и тематические контуры: предоставленный PDF-образец. Исходный спутниковый снимок не был предоставлен отдельно; участки, перекрытые условными знаками, восстановлены локально или оставлены прозрачными. Координаты ориентировочные: опорная точка 60.950251, 76.577183 (https://tur-ray.ru/nizhnevartovsk-dostoprimechatelnosti.html), масштаб образца 1:8000. CRS WGS 84 / UTM zone 43N, EPSG:32643. Точки и водоохранная зона оцифрованы с образца; не являются результатом полевых измерений или официальными границами. Точность не подтверждена контрольными точками.',encoding='utf-8')
pr.clear()
with tempfile.TemporaryDirectory() as td:
    dst=Path(td)/'relocated'; shutil.copytree(out,dst)
    assert pr.read(str(dst/project.name))
    layers=list(pr.mapLayers().values()); assert len(layers)==4 and all(v.isValid() for v in layers)
    assert sum(v.featureCount() for v in layers if isinstance(v,QgsVectorLayer))==5
    for v in layers:
        if isinstance(v,QgsVectorLayer):
            assert v.startEditing(); v.rollBack()
            assert all(f.geometry().isGeosValid() for f in v.getFeatures())
    ly=pr.layoutManager().layoutByName('Карта Комсомольского озера'); assert ly
    assert QgsLayoutExporter(ly).exportToPdf(str(dst/'check.pdf'),settings)==QgsLayoutExporter.Success
print('NATIVE_QGIS_REOPEN=PASS',Qgis.QGIS_VERSION,flush=True)
pr.clear()
