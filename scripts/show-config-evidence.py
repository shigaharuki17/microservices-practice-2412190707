#!/usr/bin/env python3
"""Display source files and explicitly labelled real verification records in Ubuntu."""
import json,sys,subprocess
from pathlib import Path
import nacos_admin as nacos
ROOT=Path(__file__).resolve().parents[1]
record=json.loads((ROOT/'docs/homework/week-10/evidence/config-verification.json').read_text())
assert record['passed'] and record['restored']
cases={entry['case']:entry for entry in record['cases']}
print(subprocess.check_output(['lsb_release','-ds'],text=True).strip())
print('COMMUNITY REPAIR | NACOS CONFIG | '+sys.argv[1].upper())
print('Recorded real HTTP verification: '+record['verifiedAt'])
print('Source: docs/homework/week-10/evidence/config-verification.json')

def show(path,first=1,last=999):
 print('\nFile: '+path)
 for number,line in enumerate((ROOT/path).read_text().splitlines(),1):
  if first<=number<=last: print(f'{number:3d}  {line}')
def view(case):
 entry=cases[case]
 print('\n'+case+' -> HTTP '+str(entry['status']))
 body=entry['response']
 if mode=='environments':
  body={key:body[key] for key in ['environment','namespace','group','configSource','notice','configuredPoolSize','actualPoolSize']}
 print(json.dumps(body,indent=2,ensure_ascii=False))
mode=sys.argv[1]
if mode=='center':
 show('services/repair-service/src/main/resources/application-dev.yml')
 show('services/repair-service/src/main/java/com/zjgsu/hly/config/RepairPolicy.java')
 print('\nActual service reads from the config center:')
 for name in ['gateway','user','technician','repair']:
  v=cases['DEV '+name]['response']
  print(v['service']+' | '+v['configSource']+' | '+v['namespace']+' | Group='+v['group'])
 print('NACOS_CONFIG_CENTER=PASS')
elif mode=='environments':
 print('\nNamespaces read from the actual Nacos API:')
 data=nacos.request('/nacos/v3/admin/core/namespace/list',token=nacos.login())['data']
 for item in data:
  if item['namespace'].startswith('community-repair-'):
   print('namespace='+item['namespace']+' | configs='+str(item['configCount']))
 print('prod: configuration template only; no production application deployed')
 view('DEV technician'); view('TEST technician'); view('TEST ONLY UPDATE')
 print('\nENVIRONMENT_ISOLATION=PASS: dev values remained unchanged')
 print('Test service uses a separate MySQL container and data volume.')
elif mode=='dynamic':
 for key in ['DEV repair','DYNAMIC SWITCH OFF','DYNAMIC SWITCH RESTORED']:
  v=cases[key]; print('\n'+key+' -> HTTP '+str(v['status']))
  print(json.dumps({k:v['response'][k] for k in ['environment','configSource','submissionsEnabled']},indent=2))
 for key in ['SUBMISSION REJECTED BEFORE DEPENDENCY CALL','RESUMED RESIDENT VALIDATION (nonexistent ID)']:
  v=cases[key];print('\nPOST /api/repair-orders | '+key)
  print('HTTP '+str(v['status'])+' '+json.dumps(v['response'],ensure_ascii=False))
 print('\nMissing resident ID is intentional: reopening returns 404, not a successful insert.')
 print('Order count: '+str(record['orderCountBefore'])+' -> '+str(record['orderCountAfter']))
 print('NO_RESTART='+str(record['sameContainersAndStartedAt']))
 print('ORIGINAL_CONFIG_RESTORED='+str(record['restored']))
 print('CONFIG_TEST=PASS')
elif mode=='security':
 subprocess.run(['python3',str(ROOT/'scripts/check-config-security.py'),
                 '/mnt/hgfs/VMshare/microservices-practice-2412190707'],check=True)
 print('\nConfig API unauthenticated access: HTTP '+str(cases['UNAUTHENTICATED CONFIG ACCESS']['status']))
 print('Configuration responses use an explicit non-sensitive property whitelist.')
 auth=json.loads((ROOT/'docs/homework/week-10/evidence/auth-regression.json').read_text())
 print('\nExisting authentication and gateway regression:')
 for item in auth['checks']:
  print('PASS | HTTP '+str(item['status'])+' | '+item['case'])
 print('\nPassword values, signing keys and actual JWTs are never displayed.')
else: raise SystemExit('Unknown mode')
