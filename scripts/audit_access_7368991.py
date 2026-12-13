# -*- coding: utf-8 -*-
import json, sys, os
from pathlib import Path
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT=Path(os.environ.get('GITHUB_WORKSPACE','.')).resolve()
OUT=ROOT/'output'
AUD=OUT/'audit'
AUD.mkdir(parents=True,exist_ok=True)
MCP=ROOT/'mcp-access'
if MCP.exists():
    sys.path.insert(0,str(MCP))

from mcp_access.lint import ac_lint_form
from mcp_access.ui import ac_screenshot
from mcp_access.core import _Session

TARGETS={
 'Кадры.accdb':{
   'forms':['Штатное расписание','Структура организации','Карточка сотрудника'],
   'reports':['Отчет_надбавки сотрудников']},
 'Географическая.accdb':{
   'forms':['Атлас мира','Климат','Население','О государстве','Политическая география','Экономическая география','Физическая география','Физическая география - Климат'],
   'reports':['Самые жаркие страны','Население','Республики']}
}

summary={}
for dbname,spec in TARGETS.items():
    db=str(OUT/dbname)
    dres={'forms':{},'reports':{}}
    for typ,key,view in [('form','forms','normal'),('report','reports','preview')]:
        for name in spec[key]:
            rec={}
            try:
                lint=ac_lint_form(db,typ,name,measure='approx',include_screenshot=False,max_violations=100)
                rec['lint']=lint
                print(dbname,typ,name,'LINT',lint.get('summary',{}),flush=True)
            except Exception as e:
                rec['lint_error']=repr(e)
                print(dbname,typ,name,'LINT_ERROR',e,flush=True)
            try:
                safe=(dbname+'__'+typ+'__'+name).replace('/','_').replace('\\','_')+'.png'
                shot=ac_screenshot(db,object_type=typ,object_name=name,output_path=str(AUD/safe),wait_ms=500,max_width=1600,open_timeout_sec=20,view=view)
                rec['screenshot']=shot
                print(dbname,typ,name,'SHOT',shot,flush=True)
            except Exception as e:
                rec['screenshot_error']=repr(e)
                print(dbname,typ,name,'SHOT_ERROR',e,flush=True)
            dres[key][name]=rec
    summary[dbname]=dres

try:
    _Session.quit()
except Exception:
    pass

(AUD/'audit.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
fail=[]
for dbname,dres in summary.items():
    for key in ('forms','reports'):
        for name,rec in dres[key].items():
            if rec.get('lint_error') or rec.get('screenshot_error'):
                fail.append(f'{dbname}:{name}:tool error')
            if rec.get('lint',{}).get('summary',{}).get('verdict')=='FAIL':
                fail.append(f'{dbname}:{name}:lint FAIL')
if fail:
    print('AUDIT_FAIL',fail,flush=True)
    raise SystemExit(2)
print('AUDIT_OK',flush=True)
