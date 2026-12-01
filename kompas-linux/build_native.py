#!/usr/bin/env python3
import base64, gzip, json, os, pathlib, sys, time, traceback

ROOT = pathlib.Path(__file__).resolve().parent
PAYLOAD = ROOT / "scheme.dxf.gz.b64"
DXF = ROOT / "950920_Схема_исправлено.dxf"
CDW = ROOT / "950920_Схема_исправлено.cdw"
B64OUT = ROOT / "950920_Схема_исправлено.cdw.b64.txt"
FRW = ROOT / "Работа_1_параметрическая.frw"
REPORT = ROOT / "950920_native_report.txt"

def log(s):
    print(s, flush=True)
    with REPORT.open("a", encoding="utf-8") as f:
        f.write(str(s) + "\n")

REPORT.write_text("", encoding="utf-8")

# Decode the exact corrected DXF passed from ChatGPT.
raw = gzip.decompress(base64.b64decode(PAYLOAD.read_text(encoding="utf-8")))
DXF.write_bytes(raw)
log(f"DXF bytes: {len(raw)}")

KOMPAS_DIR = os.environ.get("KOMPAS_DIR", "/opt/ascon/kompas3d-v25")
BIN = pathlib.Path(KOMPAS_DIR) / "Bin"
sys.path.insert(0, str(BIN))

import ksapi
from constants import constants as c

app = None
for i in range(180):
    try:
        app = ksapi.GetKompas()
    except Exception as e:
        if i % 10 == 0:
            log(f"GetKompas probe {i}: {type(e).__name__}: {e}")
    if app is not None:
        break
    time.sleep(1)

if app is None:
    raise SystemExit("KOMPAS API did not become available")

try:
    log("Application: " + str(app.GetApplicationName(True)))
except Exception as e:
    log("Application name unavailable: " + repr(e))

docs = app.GetDocuments()

# Create a real native fragment as a runner sanity check. The existing probe
# validates this with unzip -t, so if this fails KOMPAS itself is not usable.
try:
    frag = docs.Add(c.ksDocumentFragment, True)
    if frag is None:
        raise RuntimeError("Add fragment returned None")
    ok = frag.SaveAs(str(FRW))
    log(f"Native FRW SaveAs={ok}, size={FRW.stat().st_size if FRW.exists() else 0}")
except Exception:
    log("FRW sanity check failed:\n" + traceback.format_exc())
    raise

doc = None
open_errors = []

# Native API open. KOMPAS invokes its installed DWG/DXF import component.
for args in [
    (str(DXF), True, False),
    (str(DXF), False, False),
    (str(DXF), True, True),
]:
    try:
        log(f"Trying Documents.Open{args!r}")
        doc = docs.Open(*args)
        if doc is not None:
            log(f"Open succeeded, document type={doc.GetDocumentType()}")
            break
    except Exception as e:
        open_errors.append(f"Open{args!r}: {type(e).__name__}: {e}")
        log(open_errors[-1])

# Fallback to the official importer converter if normal Open did not return a doc.
if doc is None:
    importer_candidates = list(pathlib.Path(KOMPAS_DIR).rglob("dwgdxfImp.rtw"))
    log("Importer candidates: " + ", ".join(map(str, importer_candidates)))
    for imp in importer_candidates:
        try:
            conv = app.GetConverterByPath(str(imp))
            log(f"GetConverterByPath({imp}) -> {conv!r}")
            if conv is None:
                continue
            for cmd in (0, 1):
                try:
                    rv = conv.Convert(str(DXF), str(CDW), cmd, False)
                    log(f"Converter.Convert command={cmd} -> {rv}")
                except Exception as e:
                    log(f"Converter.Convert command={cmd} error: {type(e).__name__}: {e}")
                if CDW.exists() and CDW.stat().st_size > 1024:
                    break
        except Exception as e:
            log(f"Importer {imp} failed: {type(e).__name__}: {e}")
        if CDW.exists() and CDW.stat().st_size > 1024:
            break

if doc is not None:
    # Ensure a drawing, not a fragment. DXF graphical import should produce drawing type 1.
    dtype = doc.GetDocumentType()
    log(f"Imported document type: {dtype}")
    try:
        if CDW.exists():
            CDW.unlink()
        ok = doc.SaveAs(str(CDW))
        log(f"CDW SaveAs returned: {ok}")
    except Exception:
        log("CDW SaveAs failed:\n" + traceback.format_exc())

if not CDW.exists() or CDW.stat().st_size <= 1024:
    raise SystemExit("No native CDW was created")

log(f"CDW created: {CDW}, bytes={CDW.stat().st_size}")

# Strong validation through KOMPAS itself.
try:
    check = docs.Open(str(CDW), True, True)
except Exception as e:
    log(f"Reopen failed: {type(e).__name__}: {e}")
    check = None

if check is None:
    raise SystemExit("KOMPAS could not reopen generated CDW")
dtype = check.GetDocumentType()
log(f"Reopened document type: {dtype}")
if dtype != c.ksDocumentDrawing:
    raise SystemExit(f"Generated file is not ksDocumentDrawing, type={dtype}")

# Secondary structural check: modern KOMPAS CDW is a ZIP-based native container.
import zipfile
with zipfile.ZipFile(CDW, "r") as z:
    bad = z.testzip()
    names = z.namelist()
log(f"ZIP container test: {bad}; entries={len(names)}")
if bad is not None:
    raise SystemExit("CDW ZIP container is damaged")

# The existing workflow uploads *.txt, so encode the verified native CDW for retrieval.
B64OUT.write_text(base64.b64encode(CDW.read_bytes()).decode("ascii"), encoding="ascii")
log(f"Encoded verified CDW to {B64OUT.name}, chars={B64OUT.stat().st_size}")
log("NATIVE_CDW_OK")
