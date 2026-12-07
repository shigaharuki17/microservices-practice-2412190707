#!/usr/bin/env python3
"""Verify the existing personal technician service through one gateway, using only labelled new records."""
import json,time,uuid,subprocess,sys,importlib.util,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('auth_helpers',ROOT/'scripts/auth-test.py')
auth=importlib.util.module_from_spec(spec);spec.loader.exec_module(auth)
import nacos_admin as nacos
BASE=auth.BASE;OUT=ROOT/'docs/homework/week-12/evidence';OUT.mkdir(parents=True,exist_ok=True)
def command(*args):return subprocess.check_output(['docker',*args],cwd=ROOT,text=True).strip()
def change(*args):
 subprocess.run(['docker',*args],cwd=ROOT,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
def container(service):
 ids=command('compose','ps','-q',service).splitlines()
 if len(ids)!=1:raise RuntimeError('Expected one running container for '+service)
 return ids[0]
def inspect(id):return json.loads(command('inspect',id))[0]
def http(method,path,token=None,data=None):
 headers={'Content-Type':'application/json'}
 if token:headers['Authorization']='Bearer '+token
 req=urllib.request.Request(BASE+path,method=method,headers=headers,data=None if data is None else json.dumps(data).encode())
 try:response=urllib.request.urlopen(req,timeout=8)
 except urllib.error.HTTPError as error:response=error
 with response:
  text=response.read().decode();body=json.loads(text) if text else None
  return {'status':response.status,'body':body,'instance':response.headers.get('X-Instance-ID')}
def healthy(port):
 for _ in range(100):
  try:
   with urllib.request.urlopen('http://127.0.0.1:'+str(port)+'/actuator/health',timeout=3) as response:
    if response.status==200 and json.load(response)['status']=='UP':return
  except OSError:pass
  time.sleep(1)
 raise RuntimeError('Application health did not become UP at port '+str(port))
registry_token=None
def registry(count):
 global registry_token
 if registry_token is None:registry_token=nacos.login()
 for attempt in range(100):
  active=[x for x in nacos.instances(registry_token,'technician-service') if x.get('healthy') and x.get('enabled')]
  if len(active)==count:
   safe=[{'ip':x['ip'],'port':x['port'],'healthy':x['healthy']} for x in active]
   print('NACOS technician-service healthy='+str(count)+' '+','.join(x['ip']+':'+str(x['port']) for x in active),flush=True)
   return {'instances':safe,'waitAttempts':attempt}
  time.sleep(1)
 raise RuntimeError('Nacos healthy count did not reach '+str(count))
def read(record,token,expected_instance=None):
 retries=0
 for _ in range(100):
  try:result=http('GET','/api/technicians/'+str(record['id']),token)
  except OSError:result={'status':0}
  if result['status']==200 and (expected_instance is None or result['instance']==expected_instance):
   assert result['body']==record,'Business fields changed for record '+str(record['id'])
   result['waitRetries']=retries;return result
  if retries==0:print('WAIT gateway instance refresh; temporary status='+str(result['status']),flush=True)
  retries+=1;time.sleep(1)
 raise RuntimeError('Gateway could not read the expected record/instance')
def stable(record,token,instance):
 samples=[];deadline=time.monotonic()+150;consecutive=0
 while time.monotonic()<deadline:
  try:r=http('GET','/api/technicians/'+str(record['id']),token)
  except OSError:r={'status':0,'instance':None}
  ok=r['status']==200 and r['instance']==instance and r['body']==record
  samples.append({'status':r['status'],'instance':r.get('instance')})
  consecutive=consecutive+1 if ok else 0
  if consecutive>=6:
   print('ROUTE READY: 6 consecutive gateway reads from '+instance+'; probes='+str(len(samples)),flush=True)
   return samples
  if not ok:print('WAIT stale gateway route; status='+str(r['status']),flush=True)
  time.sleep(.5)
 raise RuntimeError('Gateway route did not stabilize on surviving instance')
def create(marker,suffix,token,instance):
 body={'name':marker+'-'+suffix,'phone':'138'+str(time.time_ns())[-8:],'skill':'PLUMBING','available':True}
 (OUT/'latest-write-intent.json').write_text(json.dumps({'method':'POST','path':'/api/technicians','body':body,'expectedInstance':instance},indent=2),encoding='utf-8')
 result=http('POST','/api/technicians',token,body)
 assert result['status']==201 and result['instance']==instance,'New record was not created by expected instance'
 for key,value in body.items():assert result['body'][key]==value
 return result

def run():
 healthy(8092)
 # Only the technician replica is scaled; the two existing user-service instances stay unchanged.
 current=command('compose','ps','-q','technician-service-2')
 assert not current,'Start with technician-service-2 stopped; do not overwrite an existing experiment'
 original=container('technician-service');db_container=container('technician-db')
 token=auth.login('admin','DEMO_ADMIN_PASSWORD')['accessToken']
 marker='SCALE12-'+uuid.uuid4().hex[:8]
 print('Ubuntu | Personal project - technician application scaling')
 print('GATEWAY '+BASE+' | Nacos PERSONAL_GROUP | DB technician-db/technician_db')
 print('LOGIN admin HTTP 200 (password and JWT hidden)')
 first=create(marker,'A',token,'technician-1');record_a=first['body'];read(record_a,token,'technician-1')
 print('BASELINE original container='+original[:12]+' recordA='+str(record_a['id'])+' instance=technician-1')
 print('RECORD A '+json.dumps(record_a,separators=(',',':')))
 evidence={'marker':marker,'gateway':BASE,'originalContainerId':original,'databaseContainerId':db_container,'recordA':record_a,'singleRead':read(record_a,token,'technician-1')}
 try:
  print('$ docker compose --profile scaling up -d --no-deps technician-service-2',flush=True)
  change('compose','--profile','scaling','up','-d','--no-deps','technician-service-2')
  healthy(8097);second=container('technician-service-2');evidence['secondContainerId']=second
  for service,id in [('technician-service',original),('technician-service-2',second)]:
   assert inspect(id)['State']['Running'];print('COMPOSE '+service+' id='+id[:12]+' running=true')
  evidence['twoHealthy']=registry(2)
  urls=[]
  for id in [original,second]:urls.append(next(x.split('=',1)[1] for x in inspect(id)['Config']['Env'] if x.startswith('DB_URL=')))
  assert urls[0]==urls[1] and '/technician_db' in urls[0]
  evidence['sharedDatabaseUrl']=urls[0]
  seen=set();samples=[]
  for attempt in range(150):
   sample=read(record_a,token);seen.add(sample['instance']);samples.append(sample)
   if seen=={'technician-1','technician-2'} and len(samples)>=6:break
   if attempt==10:print("WAIT gateway discovery refresh; reached="+",".join(sorted(seen)),flush=True)
   time.sleep(.5)
  (OUT/'latest-scaling-samples.json').write_text(json.dumps({'recordA':record_a,'reached':sorted(seen),'samples':samples},indent=2),encoding='utf-8')
  assert seen=={'technician-1','technician-2'},'Both instances were not reached through gateway; reached='+str(sorted(seen))
  evidence['twoInstanceReads']=samples
  print('GATEWAY GET same recordA='+str(record_a['id'])+' HTTP 200: '+', '.join(i+'='+str(sum(x['instance']==i for x in samples))+' responses' for i in sorted(seen))+'; samples='+str(len(samples)))
  print('$ docker stop '+original[:12],flush=True);change('stop',original)
  assert not inspect(original)['State']['Running'];evidence['originalStopped']=True
  evidence['afterStopRegistry']=registry(1)
  evidence['afterStopRouteProbes']=stable(record_a,token,'technician-2')
  r=read(record_a,token,'technician-2');evidence['afterOriginalStopReadA']=r
  print('ORIGINAL STOPPED: recordA='+str(record_a['id'])+' HTTP 200 instance='+r['instance']+' fieldsMatch=true retries='+str(r['waitRetries']))
  second_result=create(marker,'B',token,'technician-2');record_b=second_result['body'];evidence['recordB']=record_b
  rb=read(record_b,token,'technician-2');evidence['afterOriginalStopReadB']=rb
  print('NEW WRITE while original stopped: HTTP 201 recordB='+str(record_b['id'])+' instance=technician-2; readback HTTP 200')
  print('RECORD B '+json.dumps(record_b,separators=(',',':')))
  print('$ docker start '+original[:12],flush=True);change('start',original);healthy(8092);registry(2)
  print('$ docker compose stop technician-service-2',flush=True);change('compose','stop','technician-service-2')
  assert not inspect(second)['State']['Running'];evidence['afterScaleDownRegistry']=registry(1)
  assert inspect(original)['State']['Running']
  evidence['afterScaleDownRouteProbes']=stable(record_a,token,'technician-1')
  ra=read(record_a,token,'technician-1');rb=read(record_b,token,'technician-1')
  evidence['afterScaleDown']={'recordA':ra,'recordB':rb}
  assert container('technician-db')==db_container
  print('SCALE-DOWN: original '+original[:12]+' running; second '+second[:12]+' stopped')
  print('GATEWAY GET recordA='+str(record_a['id'])+' / recordB='+str(record_b['id'])+' HTTP 200 instance=technician-1; all fieldsMatch=true')
  print('PASS: 1 -> 2 -> original stopped (read + write) -> restored 1; database container unchanged')
  evidence['pass']=True;(OUT/'scaling-result.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
 finally:
  # Restore just the two technician containers, without deleting any data or touching other services.
  change('start',original);change('compose','stop','technician-service-2')
if __name__=='__main__':
 try:run()
 except Exception as error:
  print('SCALING TEST FAIL: '+type(error).__name__+': '+str(error),flush=True);sys.exit(1)
