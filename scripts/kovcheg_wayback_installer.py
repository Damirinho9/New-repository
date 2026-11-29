import json, pathlib, sys, time, urllib.parse, urllib.request

OUT=pathlib.Path("out_wayback"); OUT.mkdir(exist_ok=True)
targets=[
 "https://asic.ru/media/kov/KovchegSetup.exe",
 "http://asic.ru/media/kov/KovchegSetup.exe",
 "https://www.asic.ru/media/kov/KovchegSetup.exe",
 "http://www.asic.ru/media/kov/KovchegSetup.exe",
 "http://asic.ru/images/stories/sapr/KovchegSetup_29_03_21.exe",
 "http://www.asic.ru/images/stories/sapr/KovchegSetup_29_03_21.exe",
 "https://asic.ru/images/stories/sapr/KovchegSetup_29_03_21.exe",
 "https://www.asic.ru/images/stories/sapr/KovchegSetup_29_03_21.exe",
]
def get(url,timeout=90):
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req,timeout=timeout) as r:
        return r.status,dict(r.headers),r.read()
records=[]
for target in targets:
    params={"url":target,"output":"json","filter":"statuscode:200","fl":"timestamp,original,mimetype,statuscode,digest,length","collapse":"digest"}
    url="https://web.archive.org/cdx/search/cdx?"+urllib.parse.urlencode(params)
    try:
        st,h,b=get(url,60)
        arr=json.loads(b)
        if arr and len(arr)>1:
            headers=arr[0]
            for row in arr[1:]:
                rec=dict(zip(headers,row)); records.append(rec); print("FOUND",rec)
    except Exception as e:
        print("CDX_ERR",target,repr(e))
OUT.joinpath("records.json").write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding="utf-8")
for rec in reversed(records):
    ts=rec["timestamp"]; orig=rec["original"]
    url=f"https://web.archive.org/web/{ts}id_/{orig}"
    try:
        st,h,b=get(url,180)
        print("DOWNLOAD",st,len(b),b[:16],url)
        if b[:2]==b"MZ":
            OUT.joinpath("KovchegSetup_29_03_21.exe").write_bytes(b)
            OUT.joinpath("selected_record.json").write_text(json.dumps(rec,ensure_ascii=False,indent=2),encoding="utf-8")
            print("WAYBACK_INSTALLER_OK",len(b)); sys.exit(0)
    except Exception as e:
        print("DOWNLOAD_ERR",repr(e))
print("WAYBACK_NO_INSTALLER"); sys.exit(2)
