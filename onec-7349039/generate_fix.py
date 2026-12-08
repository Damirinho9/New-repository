"""Generate corrected native 1C configuration with live automatic calculations."""
import json
import sys
import subprocess
from pathlib import Path

project = Path(__file__).resolve().parent
skills = Path(sys.argv[1]).resolve() / ".claude" / "skills"
src = Path(sys.argv[2]).resolve()


def run_py(skill, script, *args):
    cmd = [sys.executable, str(skills / skill / "scripts" / script), *map(str, args)]
    subprocess.run(cmd, check=True)


def run_ps(skill, script, *args):
    cmd = ["pwsh", "-NoProfile", "-File", str(skills / skill / "scripts" / script), *map(str, args)]
    subprocess.run(cmd, check=True)


def dump(name, data):
    p = src.parent / name
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


run_py(
    "cf-init", "cf-init.py",
    "-Name", "VistellТоварныеЗапасы",
    "-Synonym", "Товарные запасы Vistell",
    "-OutputDir", src,
    "-Version", "1.1",
    "-CompatibilityMode", "Version8_3_27",
    "-FormatVersion", "2.20",
)

meta = json.loads((project / "metadata_fix.json").read_text(encoding="utf-8"))
meta.extend([
    {"type": "CommonModule", "name": "НачальноеЗаполнение", "context": "server"},
    {"type": "CommonModule", "name": "ДемоДокументы7349039", "context": "server"},
    {"type": "CommonModule", "name": "Приемка7349039", "context": "server"},
    {"type": "CommonModule", "name": "УправлениеЗапасамиСервер", "context": "server"},
])
run_py("meta-compile", "meta-compile.py", "-JsonPath", dump("metadata-fix-build.json", meta), "-OutputDir", src)

for p in (project / "modules_fix").glob("*.bsl"):
    target = src / "Documents" / p.stem / "Ext" / "ObjectModule.bsl"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(p.read_text(encoding="utf-8"), encoding="utf-8-sig")

for name, source in {
    "ДемоДокументы7349039": project / "demo_documents_fix.bsl",
    "Приемка7349039": project / "acceptance_fix.bsl",
    "УправлениеЗапасамиСервер": project / "inventory_server_fix.bsl",
}.items():
    target = src / "CommonModules" / name / "Ext" / "Module.bsl"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8-sig")

sections = {
    "НСИ": [
        "Catalog.Номенклатура", "Catalog.КатегорииНоменклатуры", "Catalog.ЕдиницыИзмерения",
        "Catalog.Поставщики", "Catalog.Сотрудники", "Catalog.Склады",
        "InformationRegister.НормативыЗапасов",
        "Constant.НаименованиеОрганизации", "Constant.ОсновнойСклад", "Constant.КонтактныеДанные",
    ],
    "ЗаявкиНаМатериалы": ["Document.ЗаявкаНаМатериалы"],
    "Закупки": ["Document.ЗаказПоставщику", "Document.ПоступлениеМатериалов", "Catalog.Поставщики"],
    "СкладскойУчет": [
        "Document.ВводНачальныхОстатков", "Document.РасходМатериалов", "Document.КорректировкаОстатков",
        "AccumulationRegister.ОстаткиМатериалов", "InformationRegister.НормативыЗапасов",
    ],
    "АналитикаИОтчеты": [
        "Report.ОстаткиМатериалов", "Report.МатериалыНижеМинимальногоЗапаса", "Report.ДвижениеМатериалов",
        "Report.РасходМатериалов", "Report.ПоставкиИРасхождения", "Report.НеисполненныеЗаказы",
        "Report.ДинамикаРасхода", "Report.РекомендуемыеЗакупки",
    ],
    "Администрирование": [
        "Catalog.Сотрудники", "Catalog.Склады", "Constant.КонтрольОтрицательныхОстатков"
    ],
}
for name, content in sections.items():
    run_py(
        "subsystem-compile", "subsystem-compile.py",
        "-DefinitionFile", dump(f"subsystem-fix-{name}.json", {"name": name, "content": content}),
        "-OutputDir", src,
    )

report_specs = {
    "ОстаткиМатериалов": ["Номенклатура", "Склад", "Количество"],
    "МатериалыНижеМинимальногоЗапаса": ["Номенклатура", "Склад", "Остаток", "МинимальныйОстаток", "ЦелевойОстаток", "РекомендованоЗаказать"],
    "ДвижениеМатериалов": ["Номенклатура", "Склад", "Приход", "Расход", "Оборот"],
    "РасходМатериалов": ["Дата", "Сотрудник", "Склад", "Номенклатура", "Количество"],
    "ПоставкиИРасхождения": ["Дата", "Поставщик", "Номенклатура", "Заказано", "Принято", "ВидРасхождения"],
    "НеисполненныеЗаказы": ["Заказ", "Поставщик", "ОжидаемаяДата", "Статус"],
    "ДинамикаРасхода": ["День", "Номенклатура", "Количество"],
    "РекомендуемыеЗакупки": ["Номенклатура", "Склад", "Остаток", "МинимальныйОстаток", "ЦелевойОстаток", "РекомендованоЗаказать"],
}
for report, fields in report_specs.items():
    template = "ОсновнаяСхемаКомпоновкиДанных"
    run_py(
        "template-add", "add-template.py",
        "-ObjectName", report,
        "-TemplateName", template,
        "-TemplateType", "DataCompositionSchema",
        "-SrcDir", src / "Reports",
        "-SetMainSKD",
    )
    query = (project / "report_queries" / f"{report}.txt").read_text(encoding="utf-8")
    skd = {
        "dataSets": [{"name": "Данные", "query": query, "fields": fields}],
        "settingsVariants": [{
            "name": "Основной",
            "title": report,
            "settings": {"selection": fields, "structure": "details"},
        }],
    }
    run_py(
        "skd-compile", "skd-compile.py",
        "-DefinitionFile", dump(f"skd-fix-{report}.json", skd),
        "-OutputPath", src / "Reports" / report / "Templates" / template / "Ext" / "Template.xml",
    )

form_titles = {
    "ЗаявкаНаМатериалы": "Заявка на материалы",
    "ЗаказПоставщику": "Заказ поставщику",
    "ПоступлениеМатериалов": "Поступление материалов",
    "КорректировкаОстатков": "Корректировка остатков",
}
for doc, title in form_titles.items():
    object_path = src / "Documents" / f"{doc}.xml"
    run_ps(
        "form-add", "form-add.ps1",
        "-ObjectPath", object_path,
        "-FormName", "ФормаДокумента",
        "-Purpose", "Object",
        "-Synonym", title,
    )
    form_path = src / "Documents" / doc / "Forms" / "ФормаДокумента" / "Ext" / "Form.xml"
    run_ps(
        "form-compile", "form-compile.ps1",
        "-JsonPath", project / "forms_fix" / f"{doc}.json",
        "-OutputPath", form_path,
    )
    module_path = form_path.parent / "Form" / "Module.bsl"
    module_path.parent.mkdir(parents=True, exist_ok=True)
    module_path.write_text(
        (project / "form_modules_fix" / f"{doc}.bsl").read_text(encoding="utf-8"),
        encoding="utf-8-sig",
    )

for role_path in sorted((project / "roles").glob("*.json")):
    run_ps(
        "role-compile", "role-compile.ps1",
        "-JsonPath", role_path,
        "-OutputDir", src,
    )

data = json.loads((project / "test-data.json").read_text(encoding="utf-8"))

def q(value):
    return '"' + str(value).replace('"', '""') + '"'

def find(cat, name):
    return f"Справочники.{cat}.НайтиПоНаименованию({q(name)}, Истина)"

lines = [
    "Функция КоличествоДокументов(ИмяДокумента)",
    "    Запрос = Новый Запрос(\"ВЫБРАТЬ КОЛИЧЕСТВО(*) КАК Количество ИЗ Документ.\" + ИмяДокумента + \" КАК Д ГДЕ НЕ Д.ПометкаУдаления\");",
    "    Выборка = Запрос.Выполнить().Выбрать();",
    "    Если Выборка.Следующий() Тогда Возврат Выборка.Количество; КонецЕсли;",
    "    Возврат 0;",
    "КонецФункции",
    "",
    "Процедура Заполнить() Экспорт",
]

for name in data["categories"]:
    lines += [
        f"    Если {find('КатегорииНоменклатуры', name)}.Пустая() Тогда",
        "        Э = Справочники.КатегорииНоменклатуры.СоздатьЭлемент();",
        f"        Э.Наименование = {q(name)};",
        "        Э.Записать();",
        "    КонецЕсли;",
    ]
for name, code in data["units"]:
    lines += [
        f"    Если {find('ЕдиницыИзмерения', name)}.Пустая() Тогда",
        "        Э = Справочники.ЕдиницыИзмерения.СоздатьЭлемент();",
        f"        Э.Наименование = {q(name)};",
        f"        Э.КодОКЕИ = {q(code)};",
        "        Э.Записать();",
        "    КонецЕсли;",
    ]
for name, inn, phone, email in data["suppliers"]:
    lines += [
        f"    Если {find('Поставщики', name)}.Пустая() Тогда",
        "        Э = Справочники.Поставщики.СоздатьЭлемент();",
        f"        Э.Наименование = {q(name)};",
        f"        Э.ИНН = {q(inn)};",
        f"        Э.Телефон = {q(phone)};",
        f"        Э.Email = {q(email)};",
        "        Э.Активен = Истина;",
        "        Э.Записать();",
        "    КонецЕсли;",
    ]
for name, position in data["employees"]:
    lines += [
        f"    Если {find('Сотрудники', name)}.Пустая() Тогда",
        "        Э = Справочники.Сотрудники.СоздатьЭлемент();",
        f"        Э.Наименование = {q(name)};",
        f"        Э.Должность = {q(position)};",
        "        Э.Активен = Истина;",
        "        Э.Записать();",
        "    КонецЕсли;",
    ]
responsibles = [data["employees"][1][0], data["employees"][4][0]]
for name, responsible in zip(data["warehouses"], responsibles):
    lines += [
        f"    Если {find('Склады', name)}.Пустая() Тогда",
        "        Э = Справочники.Склады.СоздатьЭлемент();",
        f"        Э.Наименование = {q(name)};",
        f"        Э.Ответственный = {find('Сотрудники', responsible)};",
        "        Э.Записать();",
        "    КонецЕсли;",
    ]
for name, category, unit, supplier, minimum, target, initial in data["items"]:
    lines += [
        f"    Если {find('Номенклатура', name)}.Пустая() Тогда",
        "        Э = Справочники.Номенклатура.СоздатьЭлемент();",
        f"        Э.Наименование = {q(name)};",
        f"        Э.Категория = {find('КатегорииНоменклатуры', category)};",
        f"        Э.ЕдиницаИзмерения = {find('ЕдиницыИзмерения', unit)};",
        f"        Э.ПоставщикПоУмолчанию = {find('Поставщики', supplier)};",
        "        Э.Активна = Истина;",
        "        Э.Записать();",
        "    КонецЕсли;",
    ]

lines += [
    f"    Склад = {find('Склады', 'Основной склад')};",
    "    Константы.НаименованиеОрганизации.Установить(\"Салон красоты Vistell\");",
    "    Константы.ОсновнойСклад.Установить(Склад);",
    "    Константы.КонтактныеДанные.Установить(\"Москва, Vistell; +7 495 555-01-01\");",
    "    Константы.КонтрольОтрицательныхОстатков.Установить(Истина);",
]
for name, category, unit, supplier, minimum, target, initial in data["items"]:
    lines += [
        "    ЗаписьНорматива = РегистрыСведений.НормативыЗапасов.СоздатьМенеджерЗаписи();",
        f"    ЗаписьНорматива.Номенклатура = {find('Номенклатура', name)};",
        "    ЗаписьНорматива.Склад = Склад;",
        f"    ЗаписьНорматива.МинимальныйОстаток = {minimum};",
        f"    ЗаписьНорматива.ЦелевойОстаток = {target};",
        "    ЗаписьНорматива.Записать();",
    ]

lines += [
    "    Если КоличествоДокументов(\"ВводНачальныхОстатков\") = 0 Тогда",
    "        Док = Документы.ВводНачальныхОстатков.СоздатьДокумент();",
    "        Док.Дата = Дата(2026, 11, 1, 9, 0, 0);",
    "        Док.Склад = Склад;",
]
for name, category, unit, supplier, minimum, target, initial in data["items"]:
    lines += [
        "        Строка = Док.Материалы.Добавить();",
        f"        Строка.Номенклатура = {find('Номенклатура', name)};",
        f"        Строка.Количество = {initial};",
    ]
lines += [
    "        Док.Записать(РежимЗаписиДокумента.Проведение);",
    "    КонецЕсли;",
    "    ДемоДокументы7349039.СоздатьДокументы(Склад);",
    "КонецПроцедуры",
]
seed_target = src / "CommonModules" / "НачальноеЗаполнение" / "Ext" / "Module.bsl"
seed_target.parent.mkdir(parents=True, exist_ok=True)
seed_target.write_text("\n".join(lines), encoding="utf-8-sig")

(src / "Ext" / "ManagedApplicationModule.bsl").write_text(
    (project / "managed_fix.bsl").read_text(encoding="utf-8"),
    encoding="utf-8-sig",
)

print("Vistell automatic-calculation FIX XML generation finished")
