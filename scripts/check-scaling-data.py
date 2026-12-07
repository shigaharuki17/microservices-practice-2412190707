#!/usr/bin/env python3
"""Check original business rows by their SHA-256 fingerprints; never print row contents."""
import subprocess,json,hashlib,collections,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def query(service,sql):
 return subprocess.check_output(['docker','compose','exec','-T',service,'sh','-c','MYSQL_PWD="$MYSQL_PASSWORD" mysql -u"$MYSQL_USER" -D"$MYSQL_DATABASE" -NB --raw -e "$1"','sh',sql],cwd=ROOT)
def snapshot():
 result={}
 for service in ['user-db','repair-db','technician-db']:
  for table in query(service,'SHOW TABLES').decode().splitlines():
   # Internal table names come from MySQL, not an external request.
   assert table.replace('_','').isalnum()
   rows=query(service,'SELECT * FROM `'+table+'` ORDER BY 1').splitlines()
   result[service+'/'+table]=[hashlib.sha256(row).hexdigest() for row in rows]
 return result
path=Path(sys.argv[2]);current=snapshot()
if sys.argv[1]=='before':
 path.write_text(json.dumps(current));path.chmod(0o600);print('Original row fingerprints saved privately')
else:
 old=json.loads(path.read_text());summary=[]
 for key,hashes in old.items():
  assert not (collections.Counter(hashes)-collections.Counter(current[key])),'Original rows changed in '+key
  summary.append({'table':key,'originalRows':len(hashes),'currentRows':len(current[key]),'originalRowsUnchanged':True})
 out=ROOT/'docs/homework/week-12/evidence/data-preservation.json';out.parent.mkdir(parents=True,exist_ok=True)
 out.write_text(json.dumps(summary,indent=2))
 print('DATA PRESERVATION PASS:',len(summary),'original tables; original row hashes unchanged')
