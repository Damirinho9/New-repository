import concurrent.futures, gzip, json, pathlib, sys, urllib.parse, urllib.request, time
IDS=["CC-MAIN-2026-47","CC-MAIN-2026-43","CC-MAIN-2026-39","CC-MAIN-2026-34","CC-MAIN-2026-30","CC-MAIN-2026-25","CC-MAIN-2026-21","CC-MAIN-2026-17","CC-MAIN-2026-12","CC-MAIN-2026-08","CC-MAIN-2026-04","CC-MAIN-2025-51","CC-MAIN-2025-47","CC-MAIN-2025-43","CC-MAIN-2025-38","CC-MAIN-2025-33","CC-MAIN-2025-30","CC-MAIN-2025-26","CC-MAIN-2025-21","CC-MAIN-2025-18","CC-MAIN-2025-13","CC-MAIN-2025-08","CC-MAIN-2025-05","CC-MAIN-2024-51","CC-MAIN-2024-46","CC-MAIN-2024-42","CC-MAIN-2024-38","CC-MAIN-2024-33","CC-MAIN-2024-30","CC-MAIN-2024-26","CC-MAIN-2024-22","CC-MAIN-2024-18","CC-MAIN-2024-10","CC-MAIN-2023-50","CC-MAIN-2023-40","CC-MAIN-2023-23","CC-MAIN-2023-14","CC-MAIN-2023-06","CC-MAIN-2022-49","CC-MAIN-2022-40","CC-MAIN-2022-33","CC-MAIN-2022-27","CC-MAIN-2022-21","CC-MAIN-2022-05","CC-MAIN-2021-49","CC-MAIN-2021-43","CC-MAIN-2021-39","CC-MAIN-2021-31","CC-MAIN-2021-25","CC-MAIN-2021-21","CC-MAIN-2021-17","CC-MAIN-2021-10","CC-MAIN-2021-04"]
TARGETS=["https://asic.ru/media/kov/KovchegSetup.exe","http://asic.ru/media/kov/KovchegSetup.exe","https://www.asic.ru/media/kov/KovchegSetup.exe","http://www.asic.ru/media/kov/KovchegSetup.exe"]
OUT=pathlib.Path("out_recent_cc"); OUT.mkdir(exist_ok=True)

def fetch(url,timeout=25,headers=None):
    req=urllib.request.Request(url,headers=headers or {"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req,timeout=timeout) as r: return r.status,dict(r.headers),r.read()

def query(pair):
    cid,target=pair
    u=f"https://index.commoncrawl.org/{cid}-index?"+urllib.parse.urlencode({"url":target,"output":"json"})
    try:
        st,h,b=fetch(u,25)
        txt=b.decode("utf-8","replace").strip()
        rows=[]
        if txt:
            for line in txt.splitlines():
                try:
                    row=json.loads(line); row["_collection"]=cid; rows.append(row)
                except: pass
        return {"cid":cid,"target":target,"rows":rows,"raw":txt}
    except Exception as e:
        return {"cid":cid,"target":target,"error":repr(e)}

pairs=[(i,t) for i in IDS for t in TARGETS]
results=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
    for x in concurrent.futures.as_completed([ex.submit(query,p) for p in pairs]):
        r=x.result(); results.append(r)
        if r.get("rows"): print("CAPTURE",r["cid"],r["target"],r["rows"])

OUT.joinpath("index_results.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
rows=[row for r in results for row in r.get("rows",[]) if str(row.get("status",""))=="200"]
print("TOTAL_200",len(rows))
if not rows: sys.exit(2)

def split_once(data,seps):
    for sep in seps:
        i=data.find(sep)
        if i>=0:return data[:i],data[i+len(sep):]
    raise RuntimeError("sep missing")

for row in sorted(rows,key=lambda r:int(r.get("length",0) or 0),reverse=True):
    try:
        off=int(row["offset"]); ln=int(row["length"])
        u="https://data.commoncrawl.org/"+row["filename"]
        st,h,member=fetch(u,120,{"Range":f"bytes={off}-{off+ln-1}","User-Agent":"Mozilla/5.0"})
        print("WARC",row["_collection"],st,len(member),row.get("mime"),row.get("url"))
        raw=gzip.decompress(member)
        wh,http=split_once(raw,[b"\r\n\r\n",b"\n\n"])
        hh,body=split_once(http,[b"\r\n\r\n",b"\n\n"])
        htxt=hh.decode("latin1","replace").lower()
        if "content-encoding: gzip" in htxt and body[:2]==b"\x1f\x8b": body=gzip.decompress(body)
        print("BODY",len(body),body[:16])
        if body[:2]==b"MZ":
            OUT.joinpath("KovchegSetup.exe").write_bytes(body)
            OUT.joinpath("selected_record.json").write_text(json.dumps(row,ensure_ascii=False,indent=2),encoding="utf-8")
            print("RECOVERED_MZ",len(body))
            sys.exit(0)
    except Exception as e: print("RECOVER_ERR",repr(e))
sys.exit(3)
