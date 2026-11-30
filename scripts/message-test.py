#!/usr/bin/env python3
"""Create one labelled demo order and verify its asynchronous notification through the gateway."""
import importlib.util,json,time,uuid,sys,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('auth_helpers',ROOT/'scripts/auth-test.py')
auth=importlib.util.module_from_spec(spec);spec.loader.exec_module(auth)
def check(result,status):
 if result['status']!=status:raise RuntimeError('Unexpected HTTP status '+str(result['status'])+' expected '+str(status))
 return result['body']
def run():
 token=auth.login('admin','DEMO_ADMIN_PASSWORD')['accessToken']
 print('LOGIN admin HTTP 200 (credentials and JWT hidden)',flush=True)
 before=check(auth.call('GET','/api/residents/notifications',token),200)
 resident=check(auth.call('GET','/api/residents',token),200)[0]
 marker='MQ-DEMO-'+uuid.uuid4().hex[:10]
 body={'residentId':resident['id'],'location':marker,'description':'RabbitMQ async notification verification','category':'PLUMBING'}
 outage='--outage' in sys.argv
 if outage:
  print('OUTAGE TEST: stopping only this project RabbitMQ',flush=True)
  subprocess.run(['docker','compose','stop','rabbitmq'],cwd=ROOT,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 try:
  order=check(auth.call('POST','/api/repair-orders',token,body),201)
  if outage:
   for _ in range(60):
    pending_logs=subprocess.check_output(['docker','compose','logs','--no-color','--since','2m','repair-service'],cwd=ROOT,text=True)
    retry_lines=[line[line.find('PUBLISH_RETRY'):] for line in pending_logs.splitlines() if 'PUBLISH_RETRY' in line and 'repairId='+str(order['id'])+' ' in line]
    if retry_lines:break
    time.sleep(1)
   assert retry_lines,'No retry failure log for saved order'
   print('Order committed while broker was offline; event remains pending')
   print(retry_lines[-1],flush=True)
 finally:
  if outage:
   subprocess.run(['docker','compose','start','rabbitmq'],cwd=ROOT,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
   print('RabbitMQ restarted; waiting for pending event delivery',flush=True)
 print('POST /api/repair-orders HTTP 201 repairId='+str(order['id'])+' marker='+marker,flush=True)
 for _ in range(60):
  notifications=check(auth.call('GET','/api/residents/notifications',token),200)
  matches=[n for n in notifications if n['repairId']==order['id']]
  if matches:break
  time.sleep(1)
 else:raise RuntimeError('No asynchronous notification within 60 seconds; demo order remains saved')
 notification=matches[0];assert notification['status']=='PROCESSED'
 logs=subprocess.check_output(['docker','compose','logs','--no-color','--since','3m','repair-service','user-service','user-service-2'],cwd=ROOT,text=True)
 event=notification['eventId']
 for _ in range(10):
  if 'PUBLISHED eventId='+event in logs and 'CONSUMED eventId='+event in logs:break
  time.sleep(1)
  logs=subprocess.check_output(['docker','compose','logs','--no-color','--since','3m','repair-service','user-service','user-service-2'],cwd=ROOT,text=True)
 assert 'PUBLISHED eventId='+event in logs and 'CONSUMED eventId='+event in logs
 lines=[]
 print('GET /api/residents/notifications HTTP 200')
 print(json.dumps(notification,indent=2))
 for line in logs.splitlines():
  if event in line and ('PUBLISHED eventId=' in line or 'CONSUMED eventId=' in line):
   safe=line[line.find('PUBLISHED'):] if 'PUBLISHED' in line else line[line.find('CONSUMED'):]
   print(safe);lines.append(safe)
 # Verify broker statistics after its management sampler has refreshed.
 import urllib.request,base64
 env=auth.ENV
 url='http://127.0.0.1:'+env.get('RABBIT_CONSOLE_PORT','15682')+'/api/queues/%2F/community.resident.repair-notifications'
 req=urllib.request.Request(url,headers={'Authorization':'Basic '+base64.b64encode((env.get('RABBIT_USERNAME','community_app')+':'+env['RABBIT_PASSWORD']).encode()).decode()})
 for _ in range(30):
  with urllib.request.urlopen(req,timeout=10) as response:q=json.load(response)
  if isinstance(q.get('consumers'),int) and q['consumers']>=1:break
  time.sleep(1)
 queue={k:q.get(k) for k in ['name','durable','consumers','messages_ready','messages_unacknowledged']}
 print('RABBITMQ QUEUE '+json.dumps(queue))
 assert queue['durable'] and queue['consumers']>=1
 out=ROOT/'docs/homework/week-11/evidence';out.mkdir(parents=True,exist_ok=True)
 evidence={'marker':marker,'repairId':order['id'],'request':body,'createStatus':201,'notification':notification,'logs':lines,'queue':queue,'pass':True,'outageRecovery':outage,'retryLog':retry_lines[-1] if outage else None}
 (out/('message-recovery.json' if outage else 'message-result.json')).write_text(json.dumps(evidence,indent=2),encoding='utf-8')
 print('PASS: committed order -> outbox -> RabbitMQ -> persistent notification')
 print('Demo order and notification retained; repeat runs create new labelled orders.')
if __name__=='__main__':
 try:run()
 except Exception as error:
  print('MESSAGE TEST FAIL: '+type(error).__name__+': '+str(error));sys.exit(1)
