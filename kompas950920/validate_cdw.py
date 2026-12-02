import zipfile, pathlib
p = pathlib.Path("/workspace/out/950920_Схема_исправлено.cdw")
print("SIZE=", p.stat().st_size)
print("ZIP=", zipfile.is_zipfile(p))
if not zipfile.is_zipfile(p):
    raise SystemExit("Not modern KOMPAS container")

with zipfile.ZipFile(p) as z:
    bad = z.testzip()
    print("TESTZIP=", bad)
    if bad is not None:
        raise SystemExit("CRC failure")
    blob = b""
    for n in z.namelist():
        try:
            if z.getinfo(n).file_size < 3_000_000:
                blob += z.read(n)
        except Exception:
            pass
    for marker in [b"Bolted plate", b"turovnikoff", b"CDW compatible writer"]:
        print("FORBIDDEN", marker, marker in blob)
        if marker in blob:
            raise SystemExit("foreign sample marker")
