from pathlib import Path
import zipfile,zlib,re,urllib.request,struct,math,os
import numpy as np
import ezdxf
os.environ.setdefault("MPLCONFIGDIR","/tmp/mplcfg")
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties

ROOT=Path(__file__).resolve().parent
REPO=ROOT.parent
CDW=ROOT/"sample.cdw"; FRW=ROOT/"sample.frw"
urllib.request.urlretrieve("https://raw.githubusercontent.com/turovnikoff/kompas-3d-viewer/main/examples/bolted_plate/Bolted%20plate%20drawing.cdw",CDW)
urllib.request.urlretrieve("https://raw.githubusercontent.com/turovnikoff/kompas-3d-viewer/main/examples/bolted_plate/Bolted%20plate%20fragment.frw",FRW)

def split(path):
    with zipfile.ZipFile(path) as z: c=z.read("Contents")
    assert c[:2]==b"KF"
    arr=[]; p=2
    while p+2<=len(c) and c[p]==0x78:
        d=zlib.decompressobj(); raw=d.decompress(c[p:]); used=len(c[p:])-len(d.unused_data)
        if used<=0: break
        arr.append(raw); p+=used
    return arr,c[p:]

def pack(chunks,tail):
    return b"KF"+b"".join(zlib.compress(x,6) for x in chunks)+tail

cc,ct=split(CDW); fc,ft=split(FRW)
print("cdw chunks",len(cc),"frw",len(fc))
assert sum(x.count(b"\x47\x08") for x in cc)==114
assert sum(x.count(b"\x6a\x10") for x in cc)==9
assert fc[10].count(b"\x47\x08")==114

def rewrite(src,dst,contents=None,a1=False):
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst,"w",zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            b=zin.read(info.filename)
            if info.filename=="Contents" and contents is not None: b=contents
            if info.filename=="Options.xml" and a1:
                enc="utf-16-be" if b.startswith(b"\xfe\xff") else "utf-8"
                txt=b[2:].decode(enc) if b.startswith(b"\xfe\xff") else b.decode(enc)
                txt=re.sub(r'(name="rectW" value=")[0-9.]+(")',r'\g<1>841\2',txt)
                txt=re.sub(r'(name="rectH" value=")[0-9.]+(")',r'\g<1>594\2',txt)
                b=(b"\xfe\xff"+txt.encode("utf-16-be")) if enc=="utf-16-be" else txt.encode(enc)
            zout.writestr(info,b)

# controls
rewrite(CDW,ROOT/"control_original.cdw")
rewrite(CDW,ROOT/"A_frw_contents_in_cdw.cdw",pack(fc,ft))
b=cc[:]; b[11]=fc[10]; del b[12]
rewrite(CDW,ROOT/"B_frw_geom_as_one_cdw_layer.cdw",pack(b,ct))
c=cc[:]; c[11]=fc[10]; c[12]=fc[10]
rewrite(CDW,ROOT/"C_frw_geom_twice.cdw",pack(c,ct))
rewrite(CDW,ROOT/"D_original_geom_A1_options.cdw",None,True)

# exact corrected DXF reconstructed by the workflow
DXF=REPO/"950920-native"/"950920_Схема_исправлено.dxf"
if not DXF.exists():
    raise SystemExit("Corrected DXF not restored")
doc=ezdxf.readfile(DXF); msp=doc.modelspace()
font=FontProperties(family="DejaVu Sans")
segs=[]

for e in msp.query("LINE"):
    p,q=e.dxf.start,e.dxf.end
    segs.append((float(p.x),float(p.y),float(q.x),float(q.y)))

for e in msp.query("CIRCLE"):
    c=e.dxf.center; r=float(e.dxf.radius); n=24 if r>1 else 16
    pts=[(float(c.x)+r*math.cos(2*math.pi*i/n),float(c.y)+r*math.sin(2*math.pi*i/n)) for i in range(n)]
    for i in range(n): segs.append((*pts[i],*pts[(i+1)%n]))

for e in msp.query("HATCH"):
    ed=list(e.paths[0].edges)[0]
    cx,cy=float(ed.center.x),float(ed.center.y); r=float(ed.radius); n=12
    pts=[(cx+r*math.cos(2*math.pi*i/n),cy+r*math.sin(2*math.pi*i/n)) for i in range(n)]
    for i in range(n): segs.append((*pts[i],*pts[(i+1)%n]))
    for yy in np.linspace(-r*0.8,r*0.8,5):
        half=math.sqrt(max(0,r*r-yy*yy)); segs.append((cx-half,cy+yy,cx+half,cy+yy))

for e in msp.query("TEXT"):
    txt=str(e.dxf.text)
    if not txt: continue
    h=float(e.dxf.height)
    tp=TextPath((0,0),txt,size=h,prop=font,usetex=False)
    if len(tp.vertices)==0: continue
    bb=tp.get_extents(); ins=e.get_placement()[1]
    ax,ay=float(ins.x),float(ins.y); hal=int(e.dxf.halign)
    dx=ax-((bb.x0+bb.x1)/2 if hal==1 else bb.x1 if hal==2 else bb.x0)
    for poly in tp.to_polygons(closed_only=False):
        if len(poly)<2: continue
        for p,q in zip(poly[:-1],poly[1:]):
            segs.append((float(p[0]+dx),float(p[1]+ay),float(q[0]+dx),float(q[1]+ay)))

print("VECTOR_SEGMENTS",len(segs))
assert len(segs)>20000

def find_views(raw):
    vals=[]
    for o in range(0,len(raw)-80):
        try: v=struct.unpack_from("<10d",raw,o)
        except: continue
        if v[6]==1 and v[7]==0 and v[8]==0 and v[9]==1 and all(math.isfinite(x) and abs(x)<1e7 for x in v[:6]) and abs(v[0]*v[3]-v[1]*v[2]-1)<1e-9 and abs(math.hypot(v[0],v[1])-1)<1e-9:
            vals.append(o)
    return vals

def shift_sample_geometry(raw,delta=5000.0):
    b=bytearray(raw); n=len(b); i=0; sig=b"\x00\x00\x80\x3f\x00\x00\x80\x3f"
    while i<n-34:
        if b[i:i+2]==b"\x47\x08":
            try:
                v=list(struct.unpack_from("<4d",b,i+2))
                if all(math.isfinite(x) and abs(x)<1e7 for x in v):
                    v=[x+delta for x in v]; struct.pack_into("<4d",b,i+2,*v); i+=34; continue
            except: pass
        if b[i:i+2]==b"\x6a\x10":
            try:
                v=list(struct.unpack_from("<10d",b,i+2))
                if all(math.isfinite(x) and abs(x)<1e7 for x in v) and v[6]>0 and v[7]>0:
                    v[0]+=delta; v[1]+=delta; struct.pack_into("<10d",b,i+2,*v); i+=82; continue
            except: pass
        if i>=74 and b[i:i+8]==sig and i+12<n:
            try:
                ln=struct.unpack_from("<I",b,i+8)[0]; fr=list(struct.unpack_from("<6d",b,i-74))
                if 1<=ln<=4000 and all(math.isfinite(x) and abs(x)<1e7 for x in fr):
                    fr[0]+=delta; fr[1]+=delta; struct.pack_into("<6d",b,i-74,*fr); i+=12+2*ln; continue
            except: pass
        i+=1
    return b

raws=[bytearray(x) for x in cc]
raws[11]=shift_sample_geometry(raws[11])
raws[12]=shift_sample_geometry(raws[12])
raw=raws[12]
g=bytes(raw).find(b"\x02\x00\x74\x0c"); ls=g+61
orig=cc[12]; og=orig.find(b"\x02\x00\x74\x0c"); ols=og+61; nxt=orig.find(b"\x02\x00",ols+4*36)
tail_group=bytes(raw[ls+4*36:nxt]); prefix=bytearray(raw[g:ls])
xmin=min(min(a,c) for a,b,c,d in segs); xmax=max(max(a,c) for a,b,c,d in segs)
ymin=min(min(b,d) for a,b,c,d in segs); ymax=max(max(b,d) for a,b,c,d in segs)
struct.pack_into("<6d",prefix,4,xmin,ymin,xmax,ymax,4.0,-1.0)
struct.pack_into("<I",prefix,53,len(segs))
records=b"".join(b"\x02\x00\x47\x08"+struct.pack("<4d",*s) for s in segs)
raw2=raw[:g]+prefix+records+tail_group+raw[nxt:]
views=find_views(raw2)
if not views: raise SystemExit("No view transform")
vo=views[0]; struct.pack_into("<d",raw2,vo+32,0.0); struct.pack_into("<d",raw2,vo+40,0.0)
raws[12]=raw2
rewrite(CDW,ROOT/"950920_SYNTHETIC_LINE_NATIVE.cdw",pack([bytes(x) for x in raws],ct),True)
print("SYNTH_SIZE",(ROOT/"950920_SYNTHETIC_LINE_NATIVE.cdw").stat().st_size)

for p in ROOT.glob("*.cdw"):
    with zipfile.ZipFile(p) as z: print(p.name,p.stat().st_size,z.testzip())
