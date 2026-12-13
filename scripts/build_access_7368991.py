# -*- coding: utf-8 -*-
import os, sys, time, threading, subprocess, traceback, json, shutil
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = Path(os.environ.get('GITHUB_WORKSPACE', '.')).resolve()
OUT = ROOT / 'output'
OUT.mkdir(exist_ok=True)
LOG = OUT / 'build.log'

def log(msg):
    s = f'[{time.strftime("%H:%M:%S")}] {msg}'
    print(s, flush=True)
    with LOG.open('a', encoding='utf-8') as f:
        f.write(s + '\n')

# Keep the environment simple for Access automation.
os.environ.setdefault('MCP_ACCESS_SHIFT_BYPASS', '0')
os.environ.setdefault('MCP_ACCESS_EXCLUSIVE', '0')

# Import pywin32 early so the watchdog is available before Access starts.
import pythoncom
import win32com.client
import win32gui
import win32con
import win32process
import psutil

MCP_SRC = ROOT / 'mcp-access'
if MCP_SRC.exists():
    sys.path.insert(0, str(MCP_SRC))
from mcp_access.core import _Session

# Access constants
AC_FORM=2; AC_REPORT=3
AC_DETAIL=0; AC_HEADER=1; AC_FOOTER=2; AC_PAGE_HEADER=3; AC_PAGE_FOOTER=4
AC_GROUP1_HEADER=5; AC_GROUP1_FOOTER=6; AC_GROUP2_HEADER=7; AC_GROUP2_FOOTER=8
AC_LABEL=100; AC_IMAGE=103; AC_BOUND_OBJECT_FRAME=108; AC_TEXTBOX=109; AC_LISTBOX=110; AC_COMBO=111; AC_SUBFORM=112
AC_SAVE_YES=1; AC_SAVE_NO=2
AC_VIEW_NORMAL=0; AC_VIEW_DESIGN=1; AC_VIEW_PREVIEW=2
DB_FAIL_ON_ERROR=128
DB_REL_UPDATE_CASCADE=256; DB_REL_DELETE_CASCADE=4096

STOP_WATCHDOG = threading.Event()

def _click_children(hwnd):
    preferred = ['continue','accept','ok','close','not now','skip','cancel','no','later','got it']
    buttons=[]
    def enum_child(ch, _):
        try:
            if win32gui.GetClassName(ch).lower() == 'button':
                txt = win32gui.GetWindowText(ch).strip().lower()
                if txt:
                    buttons.append((ch, txt))
        except Exception:
            pass
        return True
    try:
        win32gui.EnumChildWindows(hwnd, enum_child, None)
    except Exception:
        return False
    for word in preferred:
        for ch, txt in buttons:
            if word == txt or word in txt:
                try:
                    win32gui.PostMessage(ch, win32con.BM_CLICK, 0, 0)
                    log(f'watchdog clicked button: {txt}')
                    return True
                except Exception:
                    pass
    return False

def access_dialog_watchdog():
    while not STOP_WATCHDOG.is_set():
        try:
            ms_pids=set()
            for p in psutil.process_iter(['pid','name']):
                try:
                    if (p.info.get('name') or '').lower() == 'msaccess.exe':
                        ms_pids.add(p.info['pid'])
                except Exception:
                    pass
            def enum_top(hwnd, _):
                try:
                    if not win32gui.IsWindowVisible(hwnd):
                        return True
                    _, pid = win32process.GetWindowThreadProcessId(hwnd)
                    if pid not in ms_pids:
                        return True
                    cls = win32gui.GetClassName(hwnd)
                    title = win32gui.GetWindowText(hwnd)
                    low = (title or '').lower()
                    if cls == '#32770':
                        if not _click_children(hwnd):
                            win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
                            log(f'watchdog closed dialog: {title}')
                    elif any(k in low for k in ['privacy', 'sign in', 'activation', 'license', 'first things first', 'welcome to office']):
                        if not _click_children(hwnd):
                            win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
                            log(f'watchdog closed window: {title}')
                except Exception:
                    pass
                return True
            win32gui.EnumWindows(enum_top, None)
        except Exception as e:
            log(f'watchdog error: {e}')
        STOP_WATCHDOG.wait(1.0)

wd = threading.Thread(target=access_dialog_watchdog, daemon=True)
wd.start()


def q(s):
    if s is None:
        return 'NULL'
    return "'" + str(s).replace("'", "''") + "'"

def ident(s):
    return '[' + str(s).replace(']', ']]') + ']'

def exec_sql(db, sql):
    db.Execute(sql, DB_FAIL_ON_ERROR)

def drop_all_user_objects(app):
    # only used on brand-new DBs, but keep deterministic if re-run in place
    db=app.CurrentDb()
    for i in range(db.QueryDefs.Count-1, -1, -1):
        name=db.QueryDefs(i).Name
        if not name.startswith('~'):
            try: db.QueryDefs.Delete(name)
            except Exception: pass
    for coll, typ in [(app.CurrentProject.AllForms, AC_FORM),(app.CurrentProject.AllReports, AC_REPORT)]:
        names=[]
        for i in range(coll.Count): names.append(coll(i).Name)
        for name in names:
            try: app.DoCmd.DeleteObject(typ, name)
            except Exception: pass
    names=[]
    for i in range(db.TableDefs.Count):
        n=db.TableDefs(i).Name
        if not n.startswith('MSys') and not n.startswith('~'):
            names.append(n)
    for n in reversed(names):
        try: db.TableDefs.Delete(n)
        except Exception: pass


def create_blank_accdb(path: Path):
    if path.exists(): path.unlink()
    pythoncom.CoInitialize()
    cat = win32com.client.Dispatch('ADOX.Catalog')
    try:
        cat.Create(f'Provider=Microsoft.ACE.OLEDB.16.0;Data Source={path};Jet OLEDB:Engine Type=5')
    finally:
        cat=None
    pythoncom.CoUninitialize()
    log(f'created blank {path.name}')


def prelaunch_access(path: Path):
    exe = Path(r'C:\Program Files\Microsoft Office\root\Office16\MSACCESS.EXE')
    if not exe.exists():
        raise RuntimeError('MSACCESS.EXE not found')
    # Reduce first-run UI.
    try:
        import winreg
        for keypath in [r'Software\Microsoft\Office\16.0\Common\General']:
            k=winreg.CreateKey(winreg.HKEY_CURRENT_USER, keypath)
            for name,val in [('ShownFirstRunOptin',1),('DisableFirstRunMovie',1)]:
                winreg.SetValueEx(k,name,0,winreg.REG_DWORD,val)
            winreg.CloseKey(k)
    except Exception as e:
        log(f'registry first-run tweak skipped: {e}')
    p = subprocess.Popen([str(exe), str(path), '/nostartup'])
    log(f'prelaunched Access pid={p.pid} for {path.name}')
    time.sleep(8)
    # Move focus away from Access so it registers in ROT.
    try:
        np = subprocess.Popen(['notepad.exe'])
        time.sleep(2)
        np.terminate()
    except Exception:
        pass
    time.sleep(2)
    return p


def connect_db(path: Path):
    # Let MCP-Access own the full Access instance. It uses a dedicated STA COM
    # apartment and DispatchEx; our watchdog is already running before this call
    # and dismisses first-run/licensing dialogs that can otherwise block COM.
    app = _Session.connect(str(path))
    try:
        app.Visible = True
    except Exception:
        pass
    log(f'connected Access to {path.name}')
    return app


def create_table_sql(db, name, columns_sql):
    exec_sql(db, f'CREATE TABLE {ident(name)} ({columns_sql});')


def create_relation(db, name, parent, child, parent_field, child_field, cascade=False):
    attrs = (DB_REL_UPDATE_CASCADE | DB_REL_DELETE_CASCADE) if cascade else 0
    rel = db.CreateRelation(name, parent, child, attrs)
    fld = rel.CreateField(parent_field)
    fld.ForeignName = child_field
    rel.Fields.Append(fld)
    db.Relations.Append(rel)


def add_query(db, name, sql):
    try: db.QueryDefs.Delete(name)
    except Exception: pass
    qd=db.CreateQueryDef(name, sql)
    qd.Close()


def safe_set(obj, prop, value):
    try:
        setattr(obj, prop, value)
        return True
    except Exception:
        try:
            obj.Properties(prop).Value = value
            return True
        except Exception:
            return False


def add_label(app, owner_name, text, left, top, width=2200, height=300, report=False, section=AC_DETAIL):
    if report:
        c=app.CreateReportControl(owner_name, AC_LABEL, section, '', '', left, top, width, height)
    else:
        c=app.CreateControl(owner_name, AC_LABEL, section, '', '', left, top, width, height)
    c.Caption=text
    safe_set(c,'FontSize',10)
    return c


def add_text(app, owner_name, field, left, top, width=2600, height=300, report=False, section=AC_DETAIL, label=None, fmt=None):
    if report:
        c=app.CreateReportControl(owner_name, AC_TEXTBOX, section, '', field, left, top, width, height)
    else:
        c=app.CreateControl(owner_name, AC_TEXTBOX, section, '', field, left, top, width, height)
    if fmt:
        safe_set(c,'Format',fmt)
    safe_set(c,'FontSize',10)
    if label:
        add_label(app, owner_name, label, max(100,left-2100), top, 1900, height, report=report, section=section)
    return c


def create_simple_form(app, final_name, record_source, fields, default_view=0, width=9000, caption=None, combos=None, ole_field=None):
    f=app.CreateForm()
    auto=f.Name
    f.RecordSource=record_source
    safe_set(f,'DefaultView',default_view)
    safe_set(f,'Caption',caption or final_name)
    safe_set(f,'Width',width)
    safe_set(f,'NavigationButtons',True)
    safe_set(f,'RecordSelectors',True)
    combos=combos or {}
    y=300
    if default_view==1:
        x=200
        for fld, lab, w in fields:
            add_label(app, auto, lab, x, 120, w, 260)
            if fld in combos:
                cfg=combos[fld]
                c=app.CreateControl(auto, AC_COMBO, AC_DETAIL, '', fld, x, 450, w, 300)
                safe_set(c,'RowSourceType','Table/Query')
                safe_set(c,'RowSource',cfg['rowsource'])
                safe_set(c,'BoundColumn',1); safe_set(c,'ColumnCount',2)
                safe_set(c,'ColumnWidths','0cm;4cm')
            elif fld == ole_field:
                c=app.CreateControl(auto, AC_BOUND_OBJECT_FRAME, AC_DETAIL, '', fld, x, 450, w, 900)
                safe_set(c,'SizeMode',3)
            else:
                add_text(app, auto, fld, x, 450, w, 300)
            x += w + 120
        safe_set(f.Section(AC_DETAIL),'Height',1400 if ole_field else 850)
        safe_set(f,'Width',max(width,x+200))
    else:
        for fld, lab, w in fields:
            if fld in combos:
                add_label(app, auto, lab, 300, y, 2200, 300)
                cfg=combos[fld]
                c=app.CreateControl(auto, AC_COMBO, AC_DETAIL, '', fld, 2600, y, max(2600,w), 300)
                safe_set(c,'RowSourceType','Table/Query'); safe_set(c,'RowSource',cfg['rowsource'])
                safe_set(c,'BoundColumn',1); safe_set(c,'ColumnCount',2); safe_set(c,'ColumnWidths','0cm;4cm')
            elif fld == ole_field:
                add_label(app, auto, lab, 300, y, 2200, 300)
                c=app.CreateControl(auto, AC_BOUND_OBJECT_FRAME, AC_DETAIL, '', fld, 2600, y, 3500, 1600)
                safe_set(c,'SizeMode',3)
                y += 1350
            else:
                add_text(app, auto, fld, 2600, y, max(2600,w), 300, label=lab)
            y += 430
        safe_set(f.Section(AC_DETAIL),'Height',y+200)
    app.DoCmd.Save(AC_FORM, auto)
    app.DoCmd.Close(AC_FORM, auto, AC_SAVE_NO)
    if auto != final_name:
        app.DoCmd.Rename(final_name, AC_FORM, auto)
    log(f'form created: {final_name}')


def create_subform_physical(app):
    # child climate form
    create_simple_form(app, 'Физическая география - Климат', 'Климат', [
        ('Регион','Регион',1700),('Средняя температура июля','Температура июля',1800),
        ('Средняя температура января','Температура января',1800),('Среднегодовой уровень осадков','Осадки',1800)
    ], default_view=1, width=7600)
    # main form
    f=app.CreateForm(); auto=f.Name; f.RecordSource='Атлас мира'; safe_set(f,'Caption','Физическая география'); safe_set(f,'Width',9000)
    y=250
    for fld,lab in [('Страна','Страна'),('Часть света','Часть света'),('Площадь','Площадь, кв км'),('Рельеф','Рельеф')]:
        add_text(app,auto,fld,2600,y,3200,300,label=lab); y+=430
    sf=app.CreateControl(auto, AC_SUBFORM, AC_DETAIL, '', '', 300, y+150, 8200, 3200)
    sf.SourceObject='Form.Физическая география - Климат'
    sf.LinkMasterFields='Страна'; sf.LinkChildFields='Страна'
    safe_set(f.Section(AC_DETAIL),'Height',y+3600)
    app.DoCmd.Save(AC_FORM,auto); app.DoCmd.Close(AC_FORM,auto,AC_SAVE_NO); app.DoCmd.Rename('Физическая география',AC_FORM,auto)
    log('form created: Физическая география')


def create_report(app, final_name, record_source, fields, title=None, group_field=None, sort_field=None, sort_desc=False, single_column=False):
    r=app.CreateReport(); auto=r.Name; r.RecordSource=record_source; safe_set(r,'Caption',title or final_name); safe_set(r,'Width',10000)
    # Add report header if possible
    try:
        app.RunCommand(37)  # acCmdReportHdrFtr
    except Exception:
        pass
    try:
        if r.Section(AC_HEADER):
            r.Section(AC_HEADER).Height=500
            lab=app.CreateReportControl(auto,AC_LABEL,AC_HEADER,'','',250,100,8500,350); lab.Caption=title or final_name; safe_set(lab,'FontSize',14); safe_set(lab,'FontBold',True)
    except Exception:
        pass
    if group_field:
        idx=app.CreateGroupLevel(auto,group_field,True,False)
        try:
            r.GroupLevel(idx).SortOrder=False
            r.Section(AC_GROUP1_HEADER).Height=420
            g=app.CreateReportControl(auto,AC_TEXTBOX,AC_GROUP1_HEADER,'',group_field,300,70,5000,300)
            safe_set(g,'FontBold',True); safe_set(g,'FontSize',11)
        except Exception:
            pass
    if sort_field:
        idx2=app.CreateGroupLevel(auto,sort_field,False,False)
        try: r.GroupLevel(idx2).SortOrder=bool(sort_desc)
        except Exception: pass
    if single_column:
        y=200
        for fld,lab,w in fields:
            add_label(app,auto,lab,300,y,2600,300,report=True)
            add_text(app,auto,fld,3000,y,4200,300,report=True)
            y+=420
        r.Section(AC_DETAIL).Height=y+150
    else:
        x=250
        for fld,lab,w in fields:
            add_label(app,auto,lab,x,20,w,260,report=True,section=AC_PAGE_HEADER)
            add_text(app,auto,fld,x,80,w,300,report=True,section=AC_DETAIL)
            x+=w+80
        try:r.Section(AC_PAGE_HEADER).Height=330
        except Exception: pass
        r.Section(AC_DETAIL).Height=380
        safe_set(r,'Width',max(9000,x+200))
    app.DoCmd.Save(AC_REPORT,auto); app.DoCmd.Close(AC_REPORT,auto,AC_SAVE_NO)
    if auto != final_name: app.DoCmd.Rename(final_name,AC_REPORT,auto)
    log(f'report created: {final_name}')


def build_staff(path: Path):
    create_blank_accdb(path)
    app=connect_db(path); db=app.CurrentDb()
    create_table_sql(db,'Должности','[Код должности] COUNTER CONSTRAINT [PK_Должности] PRIMARY KEY, [Должность] TEXT(100) NOT NULL, [Оклад] CURRENCY')
    create_table_sql(db,'Отделы','[Код отдела] COUNTER CONSTRAINT [PK_Отделы] PRIMARY KEY, [Отдел] TEXT(100) NOT NULL, [Телефон_отдела] TEXT(30)')
    create_table_sql(db,'Сотрудники','[Код сотрудника] COUNTER CONSTRAINT [PK_Сотрудники] PRIMARY KEY, [Фамилия] TEXT(80), [Имя] TEXT(80), [Отчество] TEXT(80), [Адрес] TEXT(255), [Телефон_дом] TEXT(50), [Дети] LONG, [Дата_рожд] DATETIME, [Семейное_положение] LONG, [Пол] YESNO, [Надбавка] CURRENCY, [Код отдела] LONG, [Код должности] LONG')
    positions=[('Управляющий',50000),('Заместитель управляющего',40000),('Ведущий специалист',30000),('Специалист',20000)]
    for name,sal in positions: exec_sql(db,f'INSERT INTO [Должности] ([Должность],[Оклад]) VALUES ({q(name)},{sal})')
    departments=[('Кредитный','334'),('Валютный','335'),('Юридический','336'),('Отдел кадров','337'),('Информационный','338')]
    for name,tel in departments: exec_sql(db,f'INSERT INTO [Отделы] ([Отдел],[Телефон_отдела]) VALUES ({q(name)},{q(tel)})')
    # fixed eight employees from the assignment. Цветкова has a source typo after child count; use the unambiguous first address/phone and female sex implied by the record.
    emps=[
      ('Иванов','Иван','Васильевич','ул. Пушкина, д. 2, кв. 15','8-914-46-47-485',2,(1960,1,1),2,True,300,'Кредитный','Управляющий'),
      ('Петрова','Надежда','Юрьевна','ул. Ленина, д. 8, кв. 46','8-965-45-23-654',2,(1965,6,15),2,False,250,'Кредитный','Заместитель управляющего'),
      ('Сурков','Роман','Викторович','ул. Лесная, д. 45, кв. 9','8-965-498-88-88',3,(1970,7,15),2,True,400,'Кредитный','Заместитель управляющего'),
      ('Иванова','Ольга','Дмитриевна','ул. Свободы, д. 456, кв. 145','8-913-759-86-42',1,(1975,4,2),2,False,100,'Кредитный','Ведущий специалист'),
      ('Василькова','Елена','Андреевна','ул. Ленина, д. 46, кв. 14','8-945-789-99-91',2,(1979,3,24),2,False,50,'Кредитный','Ведущий специалист'),
      ('Кошкин','Максим','Викторович','ул. Морская, д. 15, кв. 48','8-913-457-78-12',1,(1980,9,15),2,True,300,'Кредитный','Ведущий специалист'),
      ('Лапкина','Марина','Сергеевна','ул. Пушкина, д. 45, кв. 18','8-915-465-96-96',0,(1988,12,20),1,False,120,'Кредитный','Специалист'),
      ('Цветкова','Анна','Викторовна','ул. Гоголя, д. 50, кв. 45','8-945-769-12-12',1,(1985,11,26),2,False,50,'Кредитный','Специалист'),
    ]
    invented=[
      ('Смирнов','Алексей','Петрович','ул. Центральная, д. 12, кв. 8','8-916-101-20-30',2,(1972,2,11),2,True,280,'Валютный','Управляющий'),
      ('Кузнецова','Ирина','Олеговна','ул. Садовая, д. 7, кв. 21','8-916-102-20-31',1,(1976,5,19),2,False,220,'Валютный','Заместитель управляющего'),
      ('Орлов','Дмитрий','Сергеевич','ул. Мира, д. 18, кв. 17','8-916-103-20-32',1,(1981,8,7),2,True,180,'Валютный','Ведущий специалист'),
      ('Павлова','Светлана','Андреевна','ул. Новая, д. 5, кв. 9','8-916-104-20-33',0,(1983,10,12),2,False,160,'Валютный','Ведущий специалист'),
      ('Морозов','Илья','Николаевич','ул. Молодежная, д. 23, кв. 14','8-916-105-20-34',0,(1989,1,23),1,True,90,'Валютный','Специалист'),
      ('Волкова','Дарья','Евгеньевна','ул. Парковая, д. 16, кв. 41','8-916-106-20-35',0,(1990,4,16),1,False,80,'Валютный','Специалист'),
      ('Соколов','Андрей','Михайлович','ул. Советская, д. 10, кв. 3','8-916-201-30-40',2,(1971,9,5),2,True,300,'Юридический','Управляющий'),
      ('Лебедева','Наталья','Игоревна','ул. Школьная, д. 14, кв. 29','8-916-202-30-41',2,(1977,11,2),2,False,240,'Юридический','Заместитель управляющего'),
      ('Новиков','Павел','Алексеевич','ул. Полевая, д. 8, кв. 6','8-916-203-30-42',1,(1980,6,18),2,True,170,'Юридический','Ведущий специалист'),
      ('Федорова','Мария','Владимировна','ул. Набережная, д. 20, кв. 52','8-916-204-30-43',1,(1982,3,27),2,False,150,'Юридический','Ведущий специалист'),
      ('Козлов','Артем','Романович','ул. Озерная, д. 4, кв. 12','8-916-205-30-44',0,(1987,7,9),1,True,110,'Юридический','Специалист'),
      ('Николаева','Оксана','Сергеевна','ул. Березовая, д. 31, кв. 7','8-916-206-30-45',0,(1991,12,14),1,False,95,'Юридический','Специалист'),
      ('Михайлова','Елена','Павловна','ул. Кирова, д. 15, кв. 18','8-916-301-40-50',2,(1974,4,8),2,False,260,'Отдел кадров','Управляющий'),
      ('Захаров','Виктор','Андреевич','ул. Тихая, д. 22, кв. 11','8-916-302-40-51',1,(1978,1,30),2,True,210,'Отдел кадров','Заместитель управляющего'),
      ('Белова','Татьяна','Ильинична','ул. Зеленая, д. 9, кв. 24','8-916-303-40-52',1,(1984,9,21),2,False,140,'Отдел кадров','Ведущий специалист'),
      ('Егоров','Кирилл','Денисович','ул. Южная, д. 6, кв. 33','8-916-304-40-53',0,(1988,5,17),1,True,85,'Отдел кадров','Специалист'),
      ('Громова','Алина','Максимовна','ул. Северная, д. 27, кв. 5','8-916-305-40-54',0,(1992,8,25),1,False,75,'Отдел кадров','Специалист'),
      ('Гусев','Сергей','Валерьевич','ул. Техническая, д. 3, кв. 4','8-916-401-50-60',2,(1975,12,3),2,True,320,'Информационный','Управляющий'),
      ('Романова','Юлия','Олеговна','ул. Инженерная, д. 19, кв. 16','8-916-402-50-61',1,(1981,2,20),2,False,230,'Информационный','Заместитель управляющего'),
      ('Макаров','Денис','Игоревич','ул. Цифровая, д. 11, кв. 10','8-916-403-50-62',0,(1989,6,11),1,True,100,'Информационный','Специалист'),
      ('Тихонова','Полина','Артемовна','ул. Сетевая, д. 25, кв. 32','8-916-404-50-63',0,(1993,10,6),1,False,90,'Информационный','Специалист'),
    ]
    emps += invented
    # lookup IDs
    pos_id={positions[i][0]:i+1 for i in range(len(positions))}; dep_id={departments[i][0]:i+1 for i in range(len(departments))}
    for e in emps:
        last,first,middle,address,phone,kids,dt,family,male,bonus,dep,pos=e
        y,m,d=dt
        sql=("INSERT INTO [Сотрудники] ([Фамилия],[Имя],[Отчество],[Адрес],[Телефон_дом],[Дети],[Дата_рожд],[Семейное_положение],[Пол],[Надбавка],[Код отдела],[Код должности]) VALUES ("
             f"{q(last)},{q(first)},{q(middle)},{q(address)},{q(phone)},{kids},DateSerial({y},{m},{d}),{family},{'True' if male else 'False'},{bonus},{dep_id[dep]},{pos_id[pos]})")
        exec_sql(db,sql)
    create_relation(db,'Должности_Сотрудники','Должности','Сотрудники','Код должности','Код должности',False)
    create_relation(db,'Отделы_Сотрудники','Отделы','Сотрудники','Код отдела','Код отдела',False)
    sql_all=("SELECT Сотрудники.[Код сотрудника], Сотрудники.Фамилия, Сотрудники.Имя, Отделы.Отдел, Должности.Должность, Сотрудники.Надбавка "
             "FROM (Отделы INNER JOIN Сотрудники ON Отделы.[Код отдела]=Сотрудники.[Код отдела]) INNER JOIN Должности ON Сотрудники.[Код должности]=Должности.[Код должности];")
    add_query(db,'Запрос_Все сотрудники',sql_all); add_query(db,'Все сотрудники',sql_all)
    create_simple_form(app,'Штатное расписание','Должности',[
        ('Код должности','Код',900),('Должность','Должность',3000),('Оклад','Оклад',1600)
    ],default_view=1,width=6200)
    create_simple_form(app,'Структура организации','Отделы',[
        ('Код отдела','Код',900),('Отдел','Отдел',3000),('Телефон_отдела','Телефон',1500)
    ],default_view=1,width=6000)
    create_simple_form(app,'Карточка сотрудника','Сотрудники',[
        ('Фамилия','Фамилия',3000),('Имя','Имя',3000),('Отчество','Отчество',3000),('Адрес','Адрес',4000),('Телефон_дом','Домашний телефон',2800),('Дети','Дети',1200),('Дата_рожд','Дата рождения',2200),('Семейное_положение','Семейное положение (1/2)',2000),('Пол','Пол',1200),('Надбавка','Надбавка, евро',1800),('Код отдела','Отдел',2800),('Код должности','Должность',3000)
    ],default_view=0,width=7600,combos={
        'Код отдела':{'rowsource':'SELECT [Код отдела], [Отдел] FROM [Отделы] ORDER BY [Отдел];'},
        'Код должности':{'rowsource':'SELECT [Код должности], [Должность] FROM [Должности] ORDER BY [Код должности];'}
    })
    create_report(app,'Отчет_надбавки сотрудников','Запрос_Все сотрудники',[
        ('Фамилия','Фамилия',1900),('Имя','Имя',1600),('Должность','Должность',2800),('Надбавка','Надбавка',1500)
    ],title='Надбавки сотрудников',group_field='Отдел',sort_field='Надбавка',sort_desc=True)
    log('Кадры built')


def draw_flags(flag_dir: Path):
    from PIL import Image, ImageDraw
    flag_dir.mkdir(exist_ok=True)
    W,H=360,220
    def save(name, drawfn):
        im=Image.new('RGB',(W,H),'white'); d=ImageDraw.Draw(im); drawfn(d,im); im.save(flag_dir/f'{name}.bmp')
    save('Австрия', lambda d,im:(d.rectangle([0,0,W,H//3],fill='red'), d.rectangle([0,H//3,W,2*H//3],fill='white'), d.rectangle([0,2*H//3,W,H],fill='red')))
    save('Аргентина', lambda d,im:(d.rectangle([0,0,W,H//3],fill=(20,150,240)), d.rectangle([0,H//3,W,2*H//3],fill='white'), d.rectangle([0,2*H//3,W,H],fill=(20,150,240)), d.ellipse([W//2-22,H//2-22,W//2+22,H//2+22],fill='gold')))
    save('Боливия', lambda d,im:(d.rectangle([0,0,W,H//3],fill='red'),d.rectangle([0,H//3,W,2*H//3],fill='yellow'),d.rectangle([0,2*H//3,W,H],fill='green')))
    save('Египет', lambda d,im:(d.rectangle([0,0,W,H//3],fill='red'),d.rectangle([0,H//3,W,2*H//3],fill='white'),d.rectangle([0,2*H//3,W,H],fill='black'),d.rectangle([W//2-8,H//2-18,W//2+8,H//2+18],fill='gold')))
    save('Израиль', lambda d,im:(d.rectangle([0,20,W,45],fill='navy'),d.rectangle([0,H-45,W,H-20],fill='navy'),d.polygon([(W//2,H//2-40),(W//2-38,H//2+25),(W//2+38,H//2+25)],outline='navy'),d.polygon([(W//2,H//2+40),(W//2-38,H//2-25),(W//2+38,H//2-25)],outline='navy')))
    save('Индия', lambda d,im:(d.rectangle([0,0,W,H//3],fill=(255,120,40)),d.rectangle([0,H//3,W,2*H//3],fill='white'),d.rectangle([0,2*H//3,W,H],fill='green'),d.ellipse([W//2-20,H//2-20,W//2+20,H//2+20],outline='blue',width=4)))
    save('Италия', lambda d,im:(d.rectangle([0,0,W//3,H],fill=(0,200,0)),d.rectangle([W//3,0,2*W//3,H],fill='white'),d.rectangle([2*W//3,0,W,H],fill='red')))
    save('Южная Корея', lambda d,im:(d.pieslice([W//2-40,H//2-40,W//2+40,H//2+40],0,180,fill='red'),d.pieslice([W//2-40,H//2-40,W//2+40,H//2+40],180,360,fill='blue')))
    save('Япония', lambda d,im:d.ellipse([W//2-55,H//2-55,W//2+55,H//2+55],fill='red'))
    def australia(d,im):
        d.rectangle([0,0,W,H],fill=(0,60,120)); d.rectangle([0,0,W//2,H//2],fill='navy'); d.line([0,0,W//2,H//2],fill='white',width=18); d.line([0,H//2,W//2,0],fill='white',width=18); d.rectangle([W//4-10,0,W//4+10,H//2],fill='red'); d.rectangle([0,H//4-10,W//2,H//4+10],fill='red');
        for x,y in [(250,45),(300,90),(230,145),(310,175),(190,110)]: d.ellipse([x-7,y-7,x+7,y+7],fill='white')
    save('Австралия',australia)


def insert_ole_flags(app, flag_dir: Path):
    # Use a temporary form bound to the table and a BoundObjectFrame. This creates embedded OLE values in the actual table.
    try:
        f=app.CreateForm(); auto=f.Name; f.RecordSource='О государстве'; safe_set(f,'Width',7000)
        cbo=app.CreateControl(auto,AC_BOUND_OBJECT_FRAME,AC_DETAIL,'','Флаг',2500,300,3600,2200)
        safe_set(cbo,'Name','FlagOLE')
        safe_set(cbo,'OLETypeAllowed',1)  # acOLEEither/embedded varies by version; set class/source before Action
        safe_set(cbo,'SizeMode',3)
        app.DoCmd.Save(AC_FORM,auto)
        app.DoCmd.Close(AC_FORM,auto,AC_SAVE_NO)
        app.DoCmd.Rename('_TMP_Флаги',AC_FORM,auto)
        app.DoCmd.OpenForm('_TMP_Флаги',AC_VIEW_NORMAL)
        form=app.Forms('_TMP_Флаги'); ctl=form.Controls('FlagOLE')
        rs=form.RecordsetClone
        for country in ['Австралия','Австрия','Аргентина','Боливия','Египет','Израиль','Индия','Италия','Южная Корея','Япония']:
            rs.FindFirst(f"[Страна]={q(country)}")
            if rs.NoMatch:
                continue
            form.Bookmark=rs.Bookmark
            path=str((flag_dir/f'{country}.bmp').resolve())
            ok=False
            for cls in ['Paint.Picture','Paintbrush Picture','Package']:
                try:
                    ctl.OLETypeAllowed=1
                    ctl.Class=cls
                    ctl.SourceDoc=path
                    ctl.Action=0  # acOLECreateEmbed
                    ok=True
                    log(f'OLE embedded {country} via {cls}')
                    break
                except Exception as e:
                    log(f'OLE try {country} via {cls} failed: {e}')
            if not ok:
                raise RuntimeError(f'Could not embed OLE flag for {country}')
        app.DoCmd.Close(AC_FORM,'_TMP_Флаги',AC_SAVE_NO)
        app.DoCmd.DeleteObject(AC_FORM,'_TMP_Флаги')
        return True
    except Exception as e:
        log(f'OLE embedding failed: {e}')
        try: app.DoCmd.Close(AC_FORM,'_TMP_Флаги',AC_SAVE_NO)
        except Exception: pass
        try: app.DoCmd.DeleteObject(AC_FORM,'_TMP_Флаги')
        except Exception: pass
        return False


def build_geo(path: Path):
    create_blank_accdb(path)
    app=connect_db(path); db=app.CurrentDb()
    create_table_sql(db,'Атлас мира','[Страна] TEXT(80) CONSTRAINT [PK_Атлас] PRIMARY KEY, [Столица] TEXT(80), [Часть света] TEXT(50), [Площадь] LONG, [Денежная единица] TEXT(50), [Рельеф] TEXT(80), [Тип экономики] TEXT(100)')
    create_table_sql(db,'Климат','[Код климата] COUNTER CONSTRAINT [PK_Климат] PRIMARY KEY, [Страна] TEXT(80), [Регион] TEXT(40), [Средняя температура июля] DOUBLE, [Средняя температура января] DOUBLE, [Среднегодовой уровень осадков] LONG')
    create_table_sql(db,'Население','[Страна] TEXT(80) CONSTRAINT [PK_Население] PRIMARY KEY, [Численность] LONG, [Плотность] LONG, [Религия] TEXT(255), [Национальность] TEXT(255)')
    create_table_sql(db,'О государстве','[Страна] TEXT(80) CONSTRAINT [PK_Государство] PRIMARY KEY, [Государственное устройство] TEXT(120), [Государственный язык] TEXT(120), [Флаг] IMAGE')
    atlas=[
      ('Израиль','Тель-Авив','Азия',20770,'шекель','равнинный','индустриально-аграрная'),
      ('Австрия','Вена','Европа',83900,'Евро','горный','сфера услуг'),
      ('Южная Корея','Сеул','Азия',99400,'вона','горно-равнинный','индустриальная'),
      ('Италия','Рим','Европа',301300,'Евро','горный','индустриальная'),
      ('Япония','Токио','Азия',377873,'иена','горный','индустриальная'),
      ('Египет','Каир','Африка',1001450,'фунт','горно-равнинный','аграрная'),
      ('Боливия','Ла-Пас','Америка',1098600,'боливиано','горный','аграрная'),
      ('Аргентина','Буэнос-Айрес','Америка',2766890,'песо','горно-равнинный','аграрная'),
      ('Индия','Нью-Дели','Азия',3287600,'рупия','горно-равнинный','аграрная'),
      ('Австралия','Канберра','Австралия',7686850,'доллар','горно-равнинный','индустриальная'),
    ]
    for r in atlas: exec_sql(db,f"INSERT INTO [Атлас мира] ([Страна],[Столица],[Часть света],[Площадь],[Денежная единица],[Рельеф],[Тип экономики]) VALUES ({q(r[0])},{q(r[1])},{q(r[2])},{r[3]},{q(r[4])},{q(r[5])},{q(r[6])})")
    climate=[('Австралия','',22,34,500),('Австрия','',20,-3,900),('Аргентина','юг',1,9,200),('Аргентина','север',18,28,500),('Боливия','',18,28,2000),('Египет','',35,25,100),('Израиль','',30,15,500),('Индия','',28,20,2500),('Италия','север',20,3,1500),('Италия','юг',27,11,1000),('Южная Корея','',26,0,1300),('Япония','север',19,-10,1200),('Япония','юг',28,16,1500)]
    for r in climate: exec_sql(db,f"INSERT INTO [Климат] ([Страна],[Регион],[Средняя температура июля],[Средняя температура января],[Среднегодовой уровень осадков]) VALUES ({q(r[0])},{q(r[1])},{r[2]},{r[3]},{r[4]})")
    population=[('Австралия',19731000,2,'христианство, ислам, иудаизм','английские потомки'),('Австрия',8100000,96,'христианство','австрийцы'),('Аргентина',38740000,14,'христианство','испанцы, индейцы, метисы'),('Боливия',8300000,7,'христианство','индейцы, метисы'),('Египет',70712000,70,'ислам','египтяне'),('Израиль',6029000,290,'иудаизм, христианство','евреи'),('Индия',1045845000,318,'индуизм','индийцы'),('Италия',57600000,191,'христианство','итальянцы'),('Южная Корея',48289000,485,'буддизм, христианство','корейцы'),('Япония',126700000,335,'буддизм, конфуцианство','японцы')]
    for r in population: exec_sql(db,f"INSERT INTO [Население] ([Страна],[Численность],[Плотность],[Религия],[Национальность]) VALUES ({q(r[0])},{r[1]},{r[2]},{q(r[3])},{q(r[4])})")
    states=[('Австралия','конституционная монархия','английский'),('Австрия','республика','немецкий'),('Аргентина','республика','испанский'),('Боливия','республика','испанский'),('Египет','республика','арабский'),('Израиль','парламентская демократия','иврит, арабский'),('Индия','республика','хинди, английский'),('Италия','республика','итальянский'),('Южная Корея','республика','корейский'),('Япония','конституционная монархия','японский')]
    for r in states: exec_sql(db,f"INSERT INTO [О государстве] ([Страна],[Государственное устройство],[Государственный язык]) VALUES ({q(r[0])},{q(r[1])},{q(r[2])})")
    create_relation(db,'Атлас_Климат','Атлас мира','Климат','Страна','Страна',True)
    create_relation(db,'Атлас_Население','Атлас мира','Население','Страна','Страна',True)
    create_relation(db,'Атлас_Государство','Атлас мира','О государстве','Страна','Страна',True)
    add_query(db,'Запрос по странам','SELECT [Страна],[Столица],[Часть света] FROM [Атлас мира];')
    add_query(db,'Наибольшие страны','SELECT [Страна],[Столица],[Часть света],[Площадь] FROM [Атлас мира] WHERE [Площадь]>1000000;')
    add_query(db,'Наименьшие страны','SELECT [Страна],[Столица],[Часть света],[Площадь] FROM [Атлас мира] WHERE [Площадь]<1000000;')
    add_query(db,'Влажные страны','SELECT [Страна],[Регион],[Среднегодовой уровень осадков] FROM [Климат] WHERE [Среднегодовой уровень осадков]>1000;')
    add_query(db,'Засушливые страны','SELECT [Страна],[Регион],[Среднегодовой уровень осадков] FROM [Климат] WHERE [Среднегодовой уровень осадков]<1000;')
    add_query(db,'Теплые страны','SELECT * FROM [Климат] WHERE ([Средняя температура января]>18 AND [Средняя температура июля]>25) OR ([Средняя температура января]>25 AND [Средняя температура июля]>18);')
    add_query(db,'Самые жаркие страны','SELECT * FROM [Климат] WHERE [Средняя температура января]>20 AND [Средняя температура июля]>20;')
    add_query(db,'Устройство','SELECT [Атлас мира].[Страна],[Атлас мира].[Столица],[О государстве].[Государственное устройство],[О государстве].[Государственный язык] FROM [Атлас мира] INNER JOIN [О государстве] ON [Атлас мира].[Страна]=[О государстве].[Страна] WHERE [О государстве].[Государственное устройство] Like "*республика*";')
    # useful saved queries for filter/sort tasks
    add_query(db,'Площадь по убыванию','SELECT * FROM [Атлас мира] ORDER BY [Площадь] DESC;')
    add_query(db,'Площадь оканчивается 00','SELECT * FROM [Атлас мира] WHERE CStr([Площадь]) Like "*00";')
    add_query(db,'Европа','SELECT * FROM [Атлас мира] WHERE [Часть света]="Европа";')
    add_query(db,'Евро или иена','SELECT * FROM [Атлас мира] WHERE [Денежная единица]="Евро" OR [Денежная единица]="иена";')
    add_query(db,'Христиане на А','SELECT * FROM [Население] WHERE [Религия] Like "*христианство*" AND [Страна] Like "А*";')
    # forms
    create_simple_form(app,'Атлас мира','Атлас мира',[(x,x,2400 if x=='Тип экономики' else 1800) for x in ['Страна','Столица','Часть света','Площадь','Денежная единица','Рельеф','Тип экономики']],default_view=0,width=8000)
    create_simple_form(app,'Климат','Климат',[(x,x,2400) for x in ['Страна','Регион','Средняя температура июля','Средняя температура января','Среднегодовой уровень осадков']],default_view=1,width=11000)
    create_simple_form(app,'Население','Население',[(x,x,3000 if x in ['Религия','Национальность'] else 2000) for x in ['Страна','Численность','Плотность','Религия','Национальность']],default_view=0,width=8000)
    create_simple_form(app,'О государстве','О государстве',[(x,x,3600 if x in ['Государственное устройство','Государственный язык'] else 2600) for x in ['Страна','Государственное устройство','Государственный язык','Флаг']],default_view=0,width=8500,ole_field='Флаг')
    # political query/form
    add_query(db,'q_Политическая география','SELECT A.[Страна],A.[Столица],G.[Государственное устройство],G.[Государственный язык],G.[Флаг] FROM [Атлас мира] AS A INNER JOIN [О государстве] AS G ON A.[Страна]=G.[Страна];')
    create_simple_form(app,'Политическая география','q_Политическая география',[(x,x,3600 if x in ['Государственное устройство','Государственный язык'] else 2600) for x in ['Страна','Столица','Государственное устройство','Государственный язык','Флаг']],default_view=0,width=8500,ole_field='Флаг')
    add_query(db,'q_Экономическая география','SELECT [Страна],[Тип экономики] AS Экономика,[Денежная единица] FROM [Атлас мира];')
    create_simple_form(app,'Экономическая география','q_Экономическая география',[(x,x,3200) for x in ['Страна','Экономика','Денежная единица']],default_view=0,width=7600)
    create_subform_physical(app)
    # reports
    create_report(app,'Самые жаркие страны','Самые жаркие страны',[(x,x,2300) for x in ['Страна','Регион','Средняя температура июля','Средняя температура января','Среднегодовой уровень осадков']],title='Самые жаркие страны')
    create_report(app,'Население','Население',[(x,x,2800) for x in ['Страна','Численность','Плотность','Религия','Национальность']],title='Население',single_column=True)
    create_report(app,'Республики','Устройство',[(x,x,2600) for x in ['Страна','Столица','Государственное устройство','Государственный язык']],title='Республики')
    # OLE flags
    flag_dir=OUT/'flags'; draw_flags(flag_dir)
    ole_ok=insert_ole_flags(app,flag_dir)
    if not ole_ok:
        raise RuntimeError('OLE flags were not embedded into all 10 records')
    log('Географическая built')


def verify_db(path: Path, expected, expected_counts=None, require_ole=False):
    # Force an actual close/reopen between build and verification.
    try:
        _Session.quit()
    except Exception:
        pass
    time.sleep(2)
    app=_Session.connect(str(path)); db=app.CurrentDb()
    tables=[]
    for i in range(db.TableDefs.Count):
        n=db.TableDefs(i).Name
        if not n.startswith('MSys') and not n.startswith('~'): tables.append(n)
    forms=[app.CurrentProject.AllForms(i).Name for i in range(app.CurrentProject.AllForms.Count)]
    reports=[app.CurrentProject.AllReports(i).Name for i in range(app.CurrentProject.AllReports.Count)]
    queries=[db.QueryDefs(i).Name for i in range(db.QueryDefs.Count) if not db.QueryDefs(i).Name.startswith('~')]
    counts={}
    for t in tables:
        rs=db.OpenRecordset(f'SELECT Count(*) AS N FROM {ident(t)}')
        counts[t]=int(rs.Fields('N').Value); rs.Close()

    # Execute every saved user query so parameter/name errors fail the build.
    query_rows={}
    for qn in queries:
        try:
            rs=db.OpenRecordset(ident(qn))
            n=0
            if not rs.BOF:
                rs.MoveLast(); n=rs.RecordCount
            query_rows[qn]=int(n)
            rs.Close()
        except Exception as e:
            raise RuntimeError(f'{path.name}: query {qn!r} cannot execute: {e}')

    # Open every form and report using the normal/preview views, then close.
    for fn in forms:
        try:
            app.DoCmd.OpenForm(fn, AC_VIEW_NORMAL)
            app.DoCmd.Close(AC_FORM, fn, AC_SAVE_NO)
        except Exception as e:
            raise RuntimeError(f'{path.name}: form {fn!r} cannot open: {e}')
    for rn in reports:
        try:
            app.DoCmd.OpenReport(rn, AC_VIEW_PREVIEW)
            app.DoCmd.Close(AC_REPORT, rn, AC_SAVE_NO)
        except Exception as e:
            raise RuntimeError(f'{path.name}: report {rn!r} cannot preview: {e}')

    ole_count=None
    if require_ole:
        rs=db.OpenRecordset('SELECT Count(*) AS N FROM [О государстве] WHERE [Флаг] Is Not Null;')
        ole_count=int(rs.Fields('N').Value); rs.Close()
        if ole_count != 10:
            raise RuntimeError(f'{path.name}: embedded flag count is {ole_count}, expected 10')

    result={'path':str(path),'tables':tables,'forms':forms,'reports':reports,'queries':queries,'counts':counts,'relations':[db.Relations(i).Name for i in range(db.Relations.Count)],'query_rows':query_rows,'ole_flag_count':ole_count}
    (OUT/(path.stem+'_verify.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    for category,names in expected.items():
        have=set(result[category])
        missing=[x for x in names if x not in have]
        if missing: raise RuntimeError(f'{path.name}: missing {category}: {missing}')
    if expected_counts:
        for table,want in expected_counts.items():
            got=counts.get(table)
            if got != want:
                raise RuntimeError(f'{path.name}: {table} has {got} rows, expected {want}')
    log(f'verified {path.name}: tables={len(tables)} forms={len(forms)} reports={len(reports)} queries={len(queries)}')


def main():
    staff=OUT/'Кадры.accdb'; geo=OUT/'Географическая.accdb'
    build_staff(staff)
    verify_db(staff,{
      'tables':['Сотрудники','Должности','Отделы'],
      'forms':['Штатное расписание','Структура организации','Карточка сотрудника'],
      'reports':['Отчет_надбавки сотрудников'],
      'queries':['Запрос_Все сотрудники']}, expected_counts={'Сотрудники':29,'Должности':4,'Отделы':5})
    build_geo(geo)
    verify_db(geo,{
      'tables':['Атлас мира','Климат','Население','О государстве'],
      'forms':['Атлас мира','Климат','Население','О государстве','Политическая география','Экономическая география','Физическая география','Физическая география - Климат'],
      'reports':['Самые жаркие страны','Население','Республики'],
      'queries':['Запрос по странам','Наибольшие страны','Наименьшие страны','Влажные страны','Засушливые страны','Теплые страны','Самые жаркие страны','Устройство']}, expected_counts={'Атлас мира':10,'Климат':13,'Население':10,'О государстве':10}, require_ole=True)
    # Close Access cleanly
    try: _Session.quit()
    except Exception: pass
    STOP_WATCHDOG.set()
    log('BUILD SUCCESS')

if __name__=='__main__':
    try:
        main()
    except Exception:
        log('FATAL:\n'+traceback.format_exc())
        try: _Session.quit()
        except Exception: pass
        STOP_WATCHDOG.set()
        raise
# trigger utf8 production rerun
