import gzip, json, pathlib, sys, time, urllib.parse, urllib.request

TARGETS = [
    "http://asic.ru/images/stories/sapr/KovchegSetup_29_03_21.exe",
    "http://www.asic.ru/images/stories/sapr/KovchegSetup_29_03_21.exe",
    "https://asic.ru/images/stories/sapr/KovchegSetup_29_03_21.exe",
    "https://www.asic.ru/images/stories/sapr/KovchegSetup_29_03_21.exe",
]
OUT = pathlib.Path("out")
OUT.mkdir(exist_ok=True)

def get(url, headers=None, timeout=40, retries=3):
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers=headers or {"User-Agent":"Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, dict(r.headers), r.read()
        except Exception as e:
            last = e
            time.sleep(1.5 * (i+1))
    raise last

def split_once(data, seps):
    for sep in seps:
        i = data.find(sep)
        if i >= 0:
            return data[:i], data[i+len(sep):]
    raise RuntimeError("separator not found")

# 1. Probe live URLs.
live_report = []
for u in TARGETS:
    try:
        status, hdrs, body = get(u, timeout=25, retries=1)
        live_report.append({"url":u,"status":status,"headers":hdrs,"bytes":len(body),"mz":body[:2] == b"MZ"})
        if status == 200 and body[:2] == b"MZ":
            p = OUT / "KovchegSetup_29_03_21.exe"
            p.write_bytes(body)
            print("LIVE_INSTALLER_OK", u, len(body))
            break
    except Exception as e:
        live_report.append({"url":u,"error":repr(e)})
OUT.joinpath("live_probe.json").write_text(json.dumps(live_report, ensure_ascii=False, indent=2), encoding="utf-8")
print("LIVE REPORT", json.dumps(live_report, ensure_ascii=False))

if OUT.joinpath("KovchegSetup_29_03_21.exe").exists():
    sys.exit(0)

# 2. Search Common Crawl indexes.
status, hdrs, data = get("https://index.commoncrawl.org/collinfo.json", timeout=30, retries=3)
colls = json.loads(data)
# Relevant archive window: installer was named 29_03_21 and page still linked it in 2022.
colls = [c for c in colls if c["id"].startswith(("CC-MAIN-2021","CC-MAIN-2022","CC-MAIN-2023"))]
records = []
for c in colls:
    index = c["cdx-api"]
    for target in TARGETS[:2]:
        q = index + "?" + urllib.parse.urlencode({"url":target,"output":"json"})
        try:
            st, h, b = get(q, timeout=30, retries=2)
            txt = b.decode("utf-8","replace").strip()
            if not txt:
                continue
            for line in txt.splitlines():
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                row["_collection"] = c["id"]
                if str(row.get("status")) == "200":
                    records.append(row)
                    print("FOUND", c["id"], row.get("timestamp"), row.get("url"), row.get("mime"), row.get("length"))
        except Exception as e:
            print("INDEX_ERR", c["id"], target, repr(e))

OUT.joinpath("commoncrawl_records.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
if not records:
    print("NO_COMMONCRAWL_CAPTURE")
    sys.exit(2)

# Prefer records detected as executable/octet-stream and larger lengths.
records.sort(key=lambda r: (
    1 if any(x in str(r.get("mime","")).lower() for x in ["msdownload","octet","exe"]) else 0,
    int(r.get("length","0") or 0)
), reverse=True)

for row in records:
    try:
        offset = int(row["offset"])
        length = int(row["length"])
        warc_url = "https://data.commoncrawl.org/" + row["filename"]
        headers = {"Range": f"bytes={offset}-{offset+length-1}", "User-Agent":"Mozilla/5.0"}
        st, rh, member = get(warc_url, headers=headers, timeout=120, retries=3)
        print("RANGE", st, len(member), warc_url, offset, length)
        raw = gzip.decompress(member)
        warc_headers, http = split_once(raw, [b"\r\n\r\n", b"\n\n"])
        http_headers, body = split_once(http, [b"\r\n\r\n", b"\n\n"])
        OUT.joinpath("recovered_http_headers.txt").write_text(http_headers.decode("latin1","replace"), encoding="utf-8")
        # If origin content itself was gzip encoded, decode.
        ht = http_headers.decode("latin1","replace").lower()
        if "content-encoding: gzip" in ht and body[:2] == b"\x1f\x8b":
            body = gzip.decompress(body)
        print("BODY", len(body), body[:16])
        if body[:2] == b"MZ":
            OUT.joinpath("KovchegSetup_29_03_21.exe").write_bytes(body)
            OUT.joinpath("selected_record.json").write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
            print("RECOVERED_INSTALLER_OK", len(body))
            sys.exit(0)
        else:
            OUT.joinpath("candidate_body.bin").write_bytes(body)
    except Exception as e:
        print("RECOVER_ERR", repr(e))

print("CAPTURE_FOUND_BUT_NO_MZ")
sys.exit(3)
