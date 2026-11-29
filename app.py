import argparse, json, sqlite3, re, os
from datetime import datetime
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs
ROOT=Path(__file__).resolve().parent
DB=ROOT/'database'/'clean_car_hub.db'
def connect():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); return c
def init():
    if not DB.exists():
        with connect() as c:
            for f in ('schema.sql','seed.sql'): c.executescript((DB.parent/f).read_text(encoding='utf-8'))
def user(c,p):
    name=str(p.get('name','')).strip(); email=str(p.get('email','')).strip().lower(); phone=str(p.get('phone','')).strip()
    if not name or len(name)>100 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email): raise ValueError('Укажите имя и корректную почту.')
    c.execute('INSERT OR IGNORE INTO users(name,email,phone) VALUES(?,?,?)',(name,email,phone))
    return c.execute('SELECT user_id FROM users WHERE email=?',(email,)).fetchone()[0]
class Handler(BaseHTTPRequestHandler):
    def reply(self,status,data,typ='application/json; charset=utf-8'):
        b=json.dumps(data,ensure_ascii=False).encode() if typ.startswith('application/json') else data
        self.send_response(status); self.send_header('Content-Type',typ); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        p=urlparse(self.path); q=parse_qs(p.query)
        with connect() as c:
            if p.path=='/api/services':
                rows=c.execute('SELECT * FROM services ORDER BY service_id').fetchall(); cat=q.get('category',[''])[0]; search=q.get('q',[''])[0].casefold(); self.reply(200,[dict(r) for r in rows if (not cat or r['category']==cat) and search in (r['name']+' '+r['description']).casefold()]); return
            if p.path=='/api/reviews':
                rows=c.execute('SELECT r.*,u.name AS customer,s.name AS service FROM reviews r JOIN users u USING(user_id) JOIN services s USING(service_id) ORDER BY review_id DESC').fetchall(); avg=c.execute('SELECT AVG(rating) FROM reviews').fetchone()[0]; sid=q.get('service',[''])[0]; rating=q.get('rating',[''])[0]; self.reply(200,{'average':round(avg or 0,2),'count':len(rows),'items':[dict(r) for r in rows if (not sid or str(r['service_id'])==sid) and (not rating or str(r['rating'])==rating)]}); return
        files={'/':('index.html','text/html'),'/booking':('index.html','text/html'),'/services':('index.html','text/html'),'/reviews':('index.html','text/html'),'/style.css':('style.css','text/css'),'/app.js':('app.js','text/javascript')}
        if p.path in files:
            f,t=files[p.path]; self.reply(200,(ROOT/'static'/f).read_bytes(),t+'; charset=utf-8'); return
        self.reply(404,{'error':'Страница не найдена'})
    def do_POST(self):
        path=urlparse(self.path).path
        if path not in ('/api/appointments','/api/reviews'): self.reply(404,{'error':'Не найдено'}); return
        try:
            length=int(self.headers.get('Content-Length',0));
            if length>20000: raise ValueError('Слишком большой запрос.')
            p=json.loads(self.rfile.read(length));
            if not isinstance(p,dict): raise ValueError('Некорректные данные.')
            with connect() as c:
                uid=user(c,p)
                if path.endswith('appointments'):
                    ids=p.get('services',[])
                    if not isinstance(ids,list) or not ids or len(set(ids))!=len(ids): raise ValueError('Выберите услуги.')
                    date=datetime.fromisoformat(p.get('date','')+'T'+p.get('time',''))
                    if date<=datetime.now() or not 9<=date.hour<20 or date.minute not in (0,30): raise ValueError('Выберите будущее время с 09:00 до 19:30.')
                    if not re.fullmatch(r'[+\d ()-]{7,20}',str(p.get('phone',''))): raise ValueError('Укажите телефон.')
                    method=p.get('payment','onsite'); ids_out=[]; total=0
                    if method not in ('onsite','demo'): raise ValueError('Выберите способ оплаты.')
                    for sid in ids:
                        row=c.execute('SELECT price FROM services WHERE service_id=?',(sid,)).fetchone()
                        if row is None: raise ValueError('Услуга не найдена.')
                        total+=row[0]; cur=c.execute('INSERT INTO appointments(user_id,service_id,appointment_date,payment_method,payment_status) VALUES(?,?,?,?,?)',(uid,sid,date.isoformat(timespec='minutes'),method,'demo_paid' if method=='demo' else 'unpaid')); ids_out.append(cur.lastrowid)
                    result={'ids':ids_out,'total':total,'payment_status':'demo_paid' if method=='demo' else 'unpaid','status':'pending'}
                else:
                    sid=int(p.get('service',0)); rating=int(p.get('rating',0)); content=str(p.get('content','')).strip()
                    if not 1<=rating<=5 or not 3<=len(content)<=1000: raise ValueError('Оценка от 1 до 5, отзыв от 3 до 1000 символов.')
                    if not c.execute('SELECT 1 FROM services WHERE service_id=?',(sid,)).fetchone(): raise ValueError('Услуга не найдена.')
                    cur=c.execute('INSERT INTO reviews(user_id,service_id,rating,content) VALUES(?,?,?,?)',(uid,sid,rating,content)); result={'id':cur.lastrowid}
            self.reply(201,result)
        except sqlite3.IntegrityError: self.reply(409,{'error':'Выбранное время уже занято или данные конфликтуют.'})
        except (ValueError,TypeError,KeyError,AttributeError) as e: self.reply(400,{'error':str(e) or 'Проверьте данные.'})
if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--host',default=os.environ.get('HOST','127.0.0.1')); ap.add_argument('--port',type=int,default=int(os.environ.get('PORT','8000'))); ap.add_argument('--init-only',action='store_true'); a=ap.parse_args(); init()
    if not a.init_only: ThreadingHTTPServer((a.host,a.port),Handler).serve_forever()
