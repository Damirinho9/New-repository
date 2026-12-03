import os, sys
sys.path.insert(0, "/opt/ascon/kompas3d-v25/Bin")
import ksapi
app = ksapi.GetKompas()
if app is None:
    raise SystemExit("KOMPAS API unavailable")
src = os.path.abspath("out/950920_Схема_исправлено.cdw")
dst = os.path.abspath("out/950920_Схема_из_CDW.pdf")
conv = app.GetConverterByPath("/opt/ascon/kompas3d-v25/Bin/libPdf2d.so")
print("PDF_CONVERTER", conv, flush=True)
if conv is None:
    raise SystemExit("Pdf2d converter unavailable")
if os.path.exists(dst):
    os.remove(dst)
r = conv.Convert(src, dst, 0, False)
size = os.path.getsize(dst) if os.path.exists(dst) else 0
print("PDF_RESULT", r, "SIZE", size, flush=True)
if not os.path.exists(dst) or size < 1000:
    raise SystemExit("PDF export failed")
