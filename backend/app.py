import os, json, re, time, threading
from datetime import datetime, timezone
from pathlib import Path
import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine, text

ROOT=Path(__file__).resolve().parents[1]
engine=create_engine(os.getenv("DATABASE_URL", "sqlite:///"+str(ROOT/"data/cache.db")))
with engine.begin() as c:
 c.execute(text("CREATE TABLE IF NOT EXISTS snapshots (municipio INTEGER, ano INTEGER, coletado TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(municipio,ano))"))
 c.execute(text("CREATE TABLE IF NOT EXISTS despesas (municipio INTEGER, ano INTEGER, funcao TEXT, nome TEXT, etapa TEXT, valor NUMERIC(20,2), populacao INTEGER, PRIMARY KEY(municipio,ano,funcao,etapa))"))
app=FastAPI(title="Município Aberto",version="1.0")
lock=threading.Lock()
BASE="https://apidatalake.tesouro.gov.br/ords/cdwhprd/siconfi/tt/dca"

def request(url, params=None):
 for attempt in range(4):
  try:
   with lock:
    r=httpx.get(url,params=params,timeout=90,follow_redirects=True)
    time.sleep(1.1)
   if r.status_code in (429,500,502,503,504):
    time.sleep(2**attempt); continue
   r.raise_for_status(); return r.json()
  except (httpx.HTTPError,ValueError):
   if attempt==3: raise HTTPException(502,"A fonte oficial está indisponível. Tente novamente.")
   time.sleep(2**attempt)
 raise HTTPException(502,"A fonte oficial está temporariamente indisponível.")

ingest_lock=threading.Lock()
def ingest(code,year,refresh=False):
 with ingest_lock:
  return _ingest(code,year,refresh)

def _ingest(code,year,refresh=False):
 with engine.connect() as c:
  found=c.execute(text("SELECT payload, coletado FROM snapshots WHERE municipio=:m AND ano=:a"),dict(m=code,a=year)).first()
 if found and not refresh: return json.loads(found[0]),found[1]
 rows=[]; offset=0
 while True:
  page=request(BASE,dict(an_exercicio=year,id_ente=code,no_anexo="DCA-Anexo I-E",offset=offset))
  rows.extend(page.get("items",[]))
  if not page.get("hasMore"): break
  offset+=page.get("limit",5000)
 stamp=datetime.now(timezone.utc).isoformat()
 with engine.begin() as c:
  args=dict(m=code,a=year)
  c.execute(text("DELETE FROM despesas WHERE municipio=:m AND ano=:a"),args)
  c.execute(text("DELETE FROM snapshots WHERE municipio=:m AND ano=:a"),args)
  c.execute(text("INSERT INTO snapshots VALUES (:m,:a,:t,:p)"),dict(**args,t=stamp,p=json.dumps(rows)))
  for r in rows:
   match=re.match(r"^(\d{2}) - (.+)$",r['conta'])
   if not match or r['cod_conta']!='TotalDespesas': continue
   c.execute(text("INSERT INTO despesas VALUES (:m,:a,:f,:n,:e,:v,:p)"),dict(**args,f=match[1],n=match[2],e=r['coluna'],v=r['valor'],p=r.get('populacao')))
 return rows,stamp

@app.get('/api/municipios')
def municipios():
 path=ROOT/'data/municipios.json'
 if path.exists(): return json.loads(path.read_text())
 data=request('https://servicodados.ibge.gov.br/api/v1/localidades/municipios',{'orderBy':'nome'})
 result=[]
 for m in data:
  uf=(m.get('microrregiao') or {}).get('mesorregiao',{}).get('UF') or m['regiao-imediata']['regiao-intermediaria']['UF']
  result.append(dict(id=m['id'],nome=m['nome'],uf=uf['sigla']))
 path.write_text(json.dumps(result)); return result

@app.get('/api/despesas/{codigo}')
def despesas(codigo:int,ano:int=Query(2025,ge=2022,le=2026),etapa:str='Despesas Liquidadas'):
 if etapa not in ['Despesas Liquidadas','Despesas Pagas','Despesas Empenhadas']: raise HTTPException(400,'Etapa inválida')
 if not any(m['id']==codigo for m in municipios()): raise HTTPException(404,'Município desconhecido')
 rows,stamp=ingest(codigo,ano)
 with engine.connect() as c:
  records=[dict(r._mapping) for r in c.execute(text("SELECT funcao,nome,valor,populacao FROM despesas WHERE municipio=:m AND ano=:a AND etapa=:e ORDER BY funcao"),dict(m=codigo,a=ano,e=etapa))]
 for r in records: r['valor']=float(r['valor']) if r['valor'] is not None else None
 return dict(ano=ano,codigo=codigo,etapa=etapa,coletado=stamp,disponivel=bool(records),funcoes=records,fonte=BASE)

@app.get('/api/health')
def health():
 with engine.connect() as c: c.execute(text('SELECT 1'))
 return {'status':'ok'}

DIST=ROOT/'frontend/dist'
if DIST.exists():
 app.mount('/assets',StaticFiles(directory=DIST/'assets'),name='assets')
 @app.get('/')
 def home(): return FileResponse(DIST/'index.html')
