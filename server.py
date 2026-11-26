from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
import sqlite3,json,secrets,datetime,os,re
from http.cookies import SimpleCookie
ROOT=Path(__file__).resolve().parent
DB=Path(os.environ.get('LUUX_DB_PATH',str(ROOT/'votes.sqlite3')))
DB.parent.mkdir(parents=True,exist_ok=True)
def db():
 c=sqlite3.connect(DB,timeout=15);c.execute('CREATE TABLE IF NOT EXISTS ballots (visitor TEXT, day TEXT, picks TEXT, PRIMARY KEY(visitor,day))');return c
def day(): return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date().isoformat()
class Handler(BaseHTTPRequestHandler):
 def visitor(self):
  c=SimpleCookie();c.load(self.headers.get('Cookie',''));v=c.get('luux');v=v.value if v else '';return v if re.fullmatch('[a-f0-9]{48}',v) else secrets.token_hex(24)
 def reply(self,data,code=200,visitor=None):
  b=json.dumps(data,ensure_ascii=False).encode();self.send_response(code);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)))
  if visitor:self.send_header('Set-Cookie',f'luux={visitor}; Path=/; HttpOnly; SameSite=Lax; Max-Age=31536000')
  self.end_headers();self.wfile.write(b)
 def do_GET(self):
  if self.path=='/api/state':
   v=self.visitor();counts=[0]*9;last=[]
   with db() as c:
    for who,d,p in c.execute('SELECT visitor,day,picks FROM ballots'):
     picks=json.loads(p)
     for i in picks:counts[i]+=1
     if who==v and d==day():last=picks
   return self.reply(dict(counts=counts,last=last),visitor=v)
  if re.fullmatch(r'/assets/idol-[1-9]\.jpg',self.path):
   b=(ROOT/self.path.lstrip('/')).read_bytes();self.send_response(200);self.send_header('Content-Type','image/jpeg');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b);return
  if self.path not in ('/','/index.html'):return self.send_error(404)
  b=(ROOT/'index.html').read_bytes();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def do_POST(self):
  if self.path!='/api/vote':return self.send_error(404)
  v=self.visitor()
  try:
   n=int(self.headers.get('Content-Length','0'));assert 0<n<=1024
   assert self.headers.get('Content-Type','').split(';')[0]=='application/json'
   p=json.loads(self.rfile.read(n))['picks'];assert isinstance(p,list) and 1<=len(p)<=5 and all(type(i)==int and 0<=i<9 for i in p) and len(set(p))==len(p)
  except Exception:return self.reply({'error':'잘못된 투표 요청'},400,v)
  try:
   with db() as c:c.execute('INSERT INTO ballots VALUES (?,?,?)',(v,day(),json.dumps(p)))
  except sqlite3.IntegrityError:return self.reply({'error':'오늘 이미 투표했습니다.'},409,v)
  self.reply({'ok':True},visitor=v)
if __name__=='__main__':
 with db():pass
 port=int(os.environ.get('PORT','8000'));print(f'http://localhost:{port}',flush=True);ThreadingHTTPServer(('0.0.0.0',port),Handler).serve_forever()
