#!/usr/bin/env python3
"""Compare pre-existing business rows using original columns, without disclosing data."""
import json,subprocess,hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TABLES={'user-db':['residents','login_accounts'],'technician-db':['technicians'],'repair-db':['repair_orders']}
def query(db,sql):
 return subprocess.check_output(['docker','compose','exec','-T',db,'sh','-c','MYSQL_PWD="$MYSQL_PASSWORD" mysql --default-character-set=utf8mb4 -u"$MYSQL_USER" -D"$MYSQL_DATABASE" -NB --raw -e "$1"','sh',sql],cwd=ROOT).decode().splitlines()
mode=sys.argv[1];path=Path(sys.argv[2])
if mode=='before':
 result={}
 for db,tables in TABLES.items():
  present=query(db,'SHOW TABLES')
  for table in tables:
   if table not in present:continue
   columns=[row.split('\t')[0] for row in query(db,'SHOW COLUMNS FROM `'+table+'`')]
   rows=query(db,'SELECT '+','.join('`'+c+'`' for c in columns)+' FROM `'+table+'` ORDER BY 1')
   result[db+'/'+table]={'columns':columns,'rows':{row.split('\t')[0]:hashlib.sha256(row.encode()).hexdigest() for row in rows}}
 path.write_text(json.dumps(result));path.chmod(0o600);print('Saved private fingerprints for existing business records')
else:
 original=json.loads(path.read_text());summary=[]
 for key,value in original.items():
  db,table=key.split('/')
  rows=query(db,'SELECT '+','.join('`'+c+'`' for c in value['columns'])+' FROM `'+table+'` ORDER BY 1')
  now={row.split('\t')[0]:hashlib.sha256(row.encode()).hexdigest() for row in rows}
  assert all(now.get(id)==digest for id,digest in value['rows'].items()),'Original row changed in '+key
  summary.append({'table':key,'originalRows':len(value['rows']),'currentRows':len(now),'originalValuesUnchanged':True})
 out=ROOT/'docs/improvements/evidence';out.mkdir(parents=True,exist_ok=True)
 (out/'data-preservation.json').write_text(json.dumps(summary,indent=2))
 print('DATA PRESERVATION PASS:',len(summary),'tables; original business field values unchanged')
