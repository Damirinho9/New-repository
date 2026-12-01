from pathlib import Path
import hashlib, zipfile, traceback, inspect
import ksapi
from constants import constants as c

ROOT = Path(__file__).resolve().parent
DXF = (ROOT / "950920_Схема_исправлено.dxf").resolve()
TARGET = (ROOT / "950920_Схема_исправлено.cdw").resolve()

app = ksapi.GetKompas()
print("APP_OBJ=", app)
if app is None:
    raise SystemExit("GetKompas returned None")
print("APP_NAME=", app.GetApplicationName(True))
print("BUILD=", app.GetBuildNumber())

matches = list(Path("/opt/ascon/kompas3d-v25").rglob("*dwgdxfImp.rtw"))
print("IMPORTERS=", [str(x) for x in matches])
if not matches:
    raise SystemExit("dwgdxfImp.rtw not found")
imp = matches[0]

conv = app.GetConverterByPath(str(imp))
print("CONVERTER=", conv)
if conv is None:
    raise SystemExit("GetConverterByPath returned None")

# Log the Python wrapper surface. This helps distinguish an unsupported API call
# from a converter/license failure.
print("CONVERTER_METHODS=", [x for x in dir(conv) if not x.startswith("_")])

def inspect_file(p):
    p=Path(p)
    print("FILE",p.name,"exists",p.exists(),"size",p.stat().st_size if p.exists() else 0)
    if not p.exists():
        return None
    b=p.read_bytes()
    print("HEAD",b[:8],"SHA256",hashlib.sha256(b).hexdigest())
    if b[:2] == b"PK":
        try:
            with zipfile.ZipFile(p) as z:
                print("ZIP_ENTRIES",z.namelist()[:30])
                print("ZIP_TEST",z.testzip())
        except Exception as e:
            print("ZIP_ERROR",repr(e))
    return b

# Direct IConverter path first: it does not call Documents.Add(), which is the
# operation that failed in the older professional smoke test.
attempts = []
for ext in ("cdw","frw"):
    for cmd in range(0, 8):
        out = TARGET if (ext=="cdw" and cmd==0) else ROOT / f"probe_cmd{cmd}.{ext}"
        if out.exists():
            out.unlink()
        try:
            r = conv.Convert(str(DXF), str(out), cmd, False)
            print("CONVERT",ext,"cmd",cmd,"result",r)
            inspect_file(out)
            attempts.append((ext,cmd,r,out.exists(),out.stat().st_size if out.exists() else 0))
            if ext == "cdw" and out.exists() and out.stat().st_size > 1024:
                # Validate by reopening with the same real KOMPAS engine.
                try:
                    doc = app.GetDocuments().Open(str(out), False, True)
                    print("REOPEN",out.name,doc)
                    if doc is not None:
                        dt=doc.GetDocumentType()
                        print("REOPEN_TYPE",dt)
                        if dt == c.ksDocumentDrawing:
                            if out != TARGET:
                                TARGET.write_bytes(out.read_bytes())
                            print("NATIVE_CDW_OK=1")
                            raise SystemExit(0)
                        try: doc.Close(c.kdDoNotSaveChanges)
                        except Exception: pass
                except SystemExit:
                    raise
                except Exception as e:
                    print("REOPEN_EXCEPTION",repr(e))
        except SystemExit:
            raise
        except Exception as e:
            print("CONVERT_EXCEPTION",ext,cmd,repr(e))
            traceback.print_exc()

# Also ask KOMPAS to open the DXF through its normal import route. This can work
# even when creating a blank document is disabled.
try:
    doc = app.GetDocuments().Open(str(DXF), False, False)
    print("OPEN_DXF_DOC=",doc)
    if doc is not None:
        print("OPEN_DXF_TYPE=",doc.GetDocumentType())
        ok=doc.SaveAs(str(TARGET))
        print("OPEN_DXF_SAVEAS=",ok)
        inspect_file(TARGET)
        if TARGET.exists() and TARGET.stat().st_size > 1024:
            check=app.GetDocuments().Open(str(TARGET),False,True)
            print("FINAL_REOPEN=",check)
            if check is not None:
                print("FINAL_TYPE=",check.GetDocumentType())
                if check.GetDocumentType()==c.ksDocumentDrawing:
                    print("NATIVE_CDW_OK=1")
                    raise SystemExit(0)
except SystemExit:
    raise
except Exception as e:
    print("OPEN_DXF_EXCEPTION",repr(e))
    traceback.print_exc()

print("ATTEMPTS=",attempts)
raise SystemExit("No native drawing CDW could be validated")
