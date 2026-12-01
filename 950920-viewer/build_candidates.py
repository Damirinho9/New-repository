from pathlib import Path
import zipfile,zlib,re,urllib.request

ROOT=Path(__file__).resolve().parent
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

rewrite(CDW,ROOT/"control_original.cdw")
rewrite(CDW,ROOT/"A_frw_contents_in_cdw.cdw",pack(fc,ft))
b=cc[:]
b[11]=fc[10]; del b[12]
rewrite(CDW,ROOT/"B_frw_geom_as_one_cdw_layer.cdw",pack(b,ct))
c=cc[:]
c[11]=fc[10]; c[12]=fc[10]
rewrite(CDW,ROOT/"C_frw_geom_twice.cdw",pack(c,ct))
rewrite(CDW,ROOT/"D_original_geom_A1_options.cdw",None,True)

for p in ROOT.glob("*.cdw"):
    with zipfile.ZipFile(p) as z:
        print(p.name,p.stat().st_size,z.testzip())
