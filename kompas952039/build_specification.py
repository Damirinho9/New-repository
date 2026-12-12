from __future__ import annotations
from pathlib import Path
import hashlib, json, time, zipfile
import ksapi
from constants import constants as c

ROOT = Path("native952039").resolve()
ROOT.mkdir(parents=True, exist_ok=True)
LOG = []

def req(v, msg):
    if v is None or (isinstance(v, bool) and not v):
        raise RuntimeError(msg)
    return v

def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.append(s)

def native_gate(path):
    p = Path(path)
    req(p.is_file() and p.stat().st_size > 1024, f"{p.name}: missing/small")
    req(zipfile.is_zipfile(p), f"{p.name}: not native KOMPAS container")
    with zipfile.ZipFile(p) as z:
        req(z.testzip() is None, f"{p.name}: CRC error")
        names = set(z.namelist())
        req({"Contents", "FileInfo"} <= names, f"{p.name}: core members missing")
    return p

def save(doc, path):
    p = Path(path).resolve()
    p.unlink(missing_ok=True)
    req(doc.SaveAs(str(p)), f"save {p.name}")
    native_gate(p)
    log("SAVED", p.name, p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest())
    return p

def close(doc):
    try:
        doc.Close(c.kdDoNotSaveChanges)
    except Exception:
        pass

def set_spec_column(obj, pred, value):
    try:
        cols = req(obj.GetColumns(), "spec columns")
        n = cols.GetCount()
    except Exception:
        return False
    ok = False
    for i in range(n):
        try:
            col = cols.GetItem(i)
            name = (col.GetColumnName() or "").strip().lower()
            if pred(name):
                col.GetText().SetStr(str(value))
                ok = True
        except Exception:
            pass
    return ok

def add_row(desc, section, designation, name, qty="1", fmt="", note=""):
    base = req(desc.GetBaseObjects(), "base objects")
    obj = req(base.Add(int(section), 0), f"add spec row {name}")
    set_spec_column(obj, lambda s: "формат" in s, fmt)
    set_spec_column(obj, lambda s: "обознач" in s, designation)
    set_spec_column(obj, lambda s: "наимен" in s, name)
    set_spec_column(obj, lambda s: s.startswith("кол") or "колич" in s, qty)
    set_spec_column(obj, lambda s: "примеч" in s, note)
    req(obj.Update(), f"spec update {name}")
    return obj

def build_specification(app):
    docs = req(app.GetDocuments(), "documents")
    doc = docs.AddWithDefaultSettings(c.ksDocumentSpecification, True)
    if doc is None:
        doc = docs.Add(c.ksDocumentSpecification, True)
    doc = req(doc, "new specification")

    try:
        doc.SetAuthor("")
    except Exception:
        pass

    descs = req(doc.GetSpecificationDescriptions(), "spec descriptions")
    desc = req(descs.GetActive(), "active specification description")

    # Документация
    add_row(desc, 5, "КР.ПМ.15.03.02.87.СБ",
            "Редуктор червячный. Сборочный чертеж", "1", "А1")

    # Детали. Нумерация синхронизирована с финальным А1.
    details = [
        # Порядок первых позиций оставлен совместимым с уже нанесенными
        # позиционными номерами на сборочном листе версии 03.12.
        ("КР.ПМ.15.03.02.87.06", "Корпус редуктора", 1, ""),
        ("КР.ПМ.15.03.02.87.02", "Вал-червяк z1=2, m=12,5", 1, "А3"),
        ("КР.ПМ.15.03.02.87.01", "Колесо червячное z2=45, m=12,5", 1, "А3"),
        ("КР.ПМ.15.03.02.87.03", "Вал выходной", 1, "А3"),
        ("КР.ПМ.15.03.02.87.04", "Шкив ведомый трехручьевой, профиль Б", 1, "А3"),
        ("КР.ПМ.15.03.02.87.05", "Крышка подшипника выходного вала", 2, "А3"),
        ("КР.ПМ.15.03.02.87.07", "Крышка корпуса", 1, ""),
        ("КР.ПМ.15.03.02.87.08", "Шпонка 14x9x70", 1, ""),
        ("КР.ПМ.15.03.02.87.09", "Шпонка 28x16x125", 1, ""),
    ]
    for des, name, qty, fmt in details:
        add_row(desc, 20, des, name, str(qty), fmt)

    # Стандартные изделия.
    standards = [
        ("Подшипник роликовый конический 30311", "2", "d=55; D=120; B=31,5"),
        ("Подшипник роликовый конический 30318", "2", "d=90; D=190; B=46,5"),
        ("Манжета входного вала", "2", "по Ø55"),
        ("Манжета выходного вала", "2", "по Ø85"),
        ("Болт М12", "24", "крышка корпуса и крышки подшипников"),
        ("Шайба 12", "24", "ГОСТ"),
        ("Пробка резьбовая", "2", "сливная и контрольная"),
    ]
    for name, qty, note in standards:
        add_row(desc, 25, "", name, qty, "", note)

    # Материалы / прочие изделия.
    add_row(desc, 30, "", "Масло редукторное", "1", "", "по уровню")
    add_row(desc, 30, "", "Прокладка разъема корпуса", "1", "", "по контуру")

    try:
        sp = ksapi.ISpecificationDocument(doc)
        result = sp.RebuildDocument()
        log("SPEC_REBUILD_RESULT", result)
    except Exception as e:
        close(doc)
        raise RuntimeError(f"spec rebuild failed: {e}")

    out = save(doc, ROOT / "952039_Спецификация.spw")
    close(doc)
    return out

def verify(app, path):
    p = native_gate(path)
    docs = req(app.GetDocuments(), "documents")
    d = req(docs.Open(str(p.resolve()), True, False), f"reopen {p.name}")
    req(d.GetDocumentType() == c.ksDocumentSpecification,
        f"{p.name}: wrong document type {d.GetDocumentType()}")
    sp = ksapi.ISpecificationDocument(d)
    rebuild = sp.RebuildDocument()
    crossed = sp.IsCrossed()
    desc = req(sp.GetSpecificationDescriptions().GetActive(), "active spec after reopen")
    rows = desc.GetBaseObjects().GetCount()
    log("SPEC_VERIFY", "rows", rows, "rebuild", rebuild, "crossed", crossed)
    req(not crossed, "specification requires rebuild")
    req(rows >= 20, f"too few specification rows: {rows}")
    close(d)
    return rows

def export_pdf(app, path):
    conv = req(app.GetConverterByPath("/opt/ascon/kompas3d-v25/Bin/libPdf2d.so"),
               "PDF converter")
    src = Path(path).resolve()
    out = src.with_suffix(".pdf")
    out.unlink(missing_ok=True)
    rc = conv.Convert(str(src), str(out), 0, False)
    req(rc and out.is_file() and out.stat().st_size > 2000, "spec PDF export")
    log("PDF_OK", out.name, out.stat().st_size)
    return out

def main():
    app = None
    for _ in range(60):
        app = ksapi.GetKompas()
        if app is not None:
            break
        time.sleep(1)
    req(app, "KOMPAS API")
    try:
        app.SetHideMessage(c.ksHideMessageYes)
    except Exception:
        pass
    log("APP", app.GetApplicationName(True), app.GetBuildNumber())

    spw = build_specification(app)
    rows = verify(app, spw)
    pdf = export_pdf(app, spw)

    manifest = {
        "order": 952039,
        "type": "native KOMPAS specification",
        "rows": rows,
        "files": [
            {"name": spw.name, "size": spw.stat().st_size,
             "sha256": hashlib.sha256(spw.read_bytes()).hexdigest()},
            {"name": pdf.name, "size": pdf.stat().st_size,
             "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest()},
        ],
    }
    (ROOT / "952039_spec_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (ROOT / "952039_spec_build.log").write_text(
        "\n".join(LOG) + "\nRESULT=SPEC_952039_PASS\n", encoding="utf-8")
    print("RESULT=SPEC_952039_PASS")

if __name__ == "__main__":
    main()
