import concurrent.futures, json, pathlib, re, urllib.parse, urllib.request, gzip, sys
out=pathlib.Path("wildcard"); out.mkdir(exist_ok=True)
ua={"User-Agent":"Mozilla/5.0"}

def get(url, timeout=90, headers=None):
    req=urllib.request.Request(url,headers=headers or ua)
    with urllib.request.urlopen(req,timeout=timeout) as r:
        return r.status,dict(r.headers),r.read()

wayback_urls=[
    "http://asic.ru/images/stories/sapr/*",
    "http://www.asic.ru/images/stories/sapr/*",
    "https://asic.ru/images/stories/sapr/*",
    "https://www.asic.ru/images/stories/sapr/*",
    "http://asic.ru/media/kov/*",
    "https://asic.ru/media/kov/*",
]
wayback=[]
for target in wayback_urls:
    q="https://web.archive.org/cdx/search/cdx?"+urllib.parse.urlencode({
        "url":target,"output":"json","filter":"statuscode:200",
        "fl":"timestamp,original,mimetype,statuscode,digest,length",
        "collapse":"urlkey"
    })
    try:
        st,h,b=get(q,120)
        arr=json.loads(b)
        if arr and len(arr)>1:
            keys=arr[0]
            for row in arr[1:]:
                rec=dict(zip(keys,row)); rec["_source"]="wayback"; wayback.append(rec)
                print("WAYBACK",rec)
    except Exception as e:
        print("WAYBACK_ERR",target,repr(e))
out.joinpath("wayback.json").write_text(json.dumps(wayback,ensure_ascii=False,indent=2),encoding="utf-8")

ids=[
"CC-MAIN-2021-17","CC-MAIN-2021-21","CC-MAIN-2021-25","CC-MAIN-2021-31","CC-MAIN-2021-39","CC-MAIN-2021-43","CC-MAIN-2021-49",
"CC-MAIN-2022-05","CC-MAIN-2022-21","CC-MAIN-2022-27","CC-MAIN-2022-33","CC-MAIN-2022-40","CC-MAIN-2022-49",
"CC-MAIN-2023-06","CC-MAIN-2023-14","CC-MAIN-2023-23","CC-MAIN-2023-40","CC-MAIN-2023-50",
"CC-MAIN-2024-10","CC-MAIN-2024-22","CC-MAIN-2024-42","CC-MAIN-2024-51",
"CC-MAIN-2025-05","CC-MAIN-2025-21","CC-MAIN-2025-43","CC-MAIN-2025-51",
"CC-MAIN-2026-04","CC-MAIN-2026-21","CC-MAIN-2026-43","CC-MAIN-2026-47"
]
prefixes=[
"http://asic.ru/images/stories/sapr/","http://www.asic.ru/images/stories/sapr/",
"https://asic.ru/images/stories/sapr/","https://www.asic.ru/images/stories/sapr/",
"http://asic.ru/media/kov/","https://asic.ru/media/kov/",
"http://www.asic.ru/media/kov/","https://www.asic.ru/media/kov/"
]
def cc_query(pair):
    cid,prefix=pair
    q="https://index.commoncrawl.org/"+cid+"-index?"+urllib.parse.urlencode({
        "url":prefix,"matchType":"prefix","output":"json"
    })
    try:
        st,h,b=get(q,35)
        rows=[]
        for line in b.decode("utf-8","replace").splitlines():
            try:
                r=json.loads(line); r["_collection"]=cid; rows.append(r)
            except Exception:
                pass
        return rows
    except Exception as e:
        print("CC_ERR",cid,prefix,repr(e)); return []

cc=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
    futs=[ex.submit(cc_query,p) for p in [(i,p) for i in ids for p in prefixes]]
    for f in concurrent.futures.as_completed(futs):
        cc.extend(f.result())
out.joinpath("commoncrawl.json").write_text(json.dumps(cc,ensure_ascii=False,indent=2),encoding="utf-8")
interesting=[]
for r in wayback+cc:
    u=str(r.get("original") or r.get("url") or "")
    if re.search(r"kovcheg|ковчег|\.exe(?:$|\?)|\.zip(?:$|\?)|\.rar(?:$|\?)|\.7z(?:$|\?)",u,re.I):
        interesting.append(r)
        print("INTERESTING",r)
out.joinpath("interesting.json").write_text(json.dumps(interesting,ensure_ascii=False,indent=2),encoding="utf-8")
print("TOTAL_WAYBACK",len(wayback),"TOTAL_CC",len(cc),"INTERESTING",len(interesting))

def split_once(data,seps):
    for sep in seps:
        i=data.find(sep)
        if i>=0: return data[:i],data[i+len(sep):]
    raise RuntimeError("separator missing")

for r in interesting:
    if "_collection" not in r or not r.get("filename") or not r.get("offset") or not r.get("length"):
        continue
    try:
        off=int(r["offset"]); ln=int(r["length"])
        u="https://data.commoncrawl.org/"+r["filename"]
        st,h,member=get(u,180,{"Range":f"bytes={off}-{off+ln-1}","User-Agent":"Mozilla/5.0"})
        raw=gzip.decompress(member)
        wh,http=split_once(raw,[b"\r\n\r\n",b"\n\n"])
        hh,body=split_once(http,[b"\r\n\r\n",b"\n\n"])
        htxt=hh.decode("latin1","replace").lower()
        if "content-encoding: gzip" in htxt and body[:2]==b"\x1f\x8b":
            body=gzip.decompress(body)
        print("BODY",r.get("url"),len(body),body[:8])
        if body[:2]==b"MZ":
            out.joinpath("KovchegSetup.exe").write_bytes(body)
            out.joinpath("selected_record.json").write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
            print("RECOVERED_PE",r.get("url"),len(body))
            sys.exit(0)
    except Exception as e:
        print("RECOVER_ERR",r.get("url"),repr(e))
sys.exit(2)
