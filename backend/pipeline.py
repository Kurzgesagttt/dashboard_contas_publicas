import argparse, logging
from app import ingest, municipios
logging.basicConfig(level=logging.INFO)
p=argparse.ArgumentParser(); p.add_argument('--all',action='store_true'); p.add_argument('--municipio',type=int,default=3541604); p.add_argument('--refresh',action='store_true'); args=p.parse_args()
failed=[]
for code in ([m['id'] for m in municipios()] if args.all else [args.municipio]):
 for year in range(2022,2027):
  try:
   rows,stamp=ingest(code,year,args.refresh); logging.info('%s %s: %s registros',code,year,len(rows))
  except Exception as e: failed.append((code,year)); logging.error('%s %s: %s',code,year,e)
if failed: raise SystemExit(f'Falhas para reprocessar: {failed}')
