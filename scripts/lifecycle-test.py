#!/usr/bin/env python3
"""Verify the real lifecycle through the gateway; keep demo data, never print credentials."""
import json,os,time,uuid,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for line in (ROOT/'.env').read_text().splitlines():
 if line.strip() and not line.lstrip().startswith('#') and '=' in line:
  k,v=line.split('=',1);os.environ.setdefault(k,v.strip().strip('"').strip("'"))
BASE=os.getenv('LIFECYCLE_BASE_URL','http://127.0.0.1:'+os.getenv('GATEWAY_PORT','18081'))
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def call(method,path,data=None,token=None):
 h={'Content-Type':'application/json'}
 if token:h['Authorization']='Bearer '+token
 req=urllib.request.Request(BASE+path,headers=h,method=method,data=None if data is None else json.dumps(data).encode())
 try:
  with opener.open(req,timeout=15) as r:return r.status,json.load(r)
 except urllib.error.HTTPError as e:
  return e.code,None

def main():
 print('Ubuntu | Community repair - completion, rework and acceptance',flush=True)
 print('Gateway '+BASE+' | credentials and JWT hidden',flush=True)
 admin=None
 for attempt in range(60):
  try:
   status,data=call('POST','/api/auth/login',{'username':'admin','password':os.environ['DEMO_ADMIN_PASSWORD']})
   if status==200:admin=data['accessToken'];break
  except (OSError,ValueError):pass
  time.sleep(2)
 assert admin,'Gateway login not ready'
 for attempt in range(60):
  try:
   ready=all(call('GET',path,token=admin)[0]==200 for path in ['/api/repair-orders','/api/portal/residents','/api/portal/technicians'])
   if ready:break
  except (OSError,ValueError):pass
  time.sleep(2)
 else:raise RuntimeError('Business routes not ready; no demo writes attempted')
 print('READY: gateway and three business routes available',flush=True)
 status,data=call('POST','/api/auth/login',{'username':'resident','password':os.environ['DEMO_RESIDENT_PASSWORD']});assert status==200
 residentToken=data['accessToken']
 marker='LIFE-'+uuid.uuid4().hex[:8];phone='19'+str(time.time_ns())[-9:]
 status,resident=call('POST','/api/portal/residents',{'name':marker,'phone':phone},admin);assert status==201, 'Create failed HTTP '+str(status)
 status,technician=call('POST','/api/portal/technicians',{'name':marker,'phone':'18'+phone[2:],'skill':'PLUMBING','available':True},admin);assert status==201, 'Create failed HTTP '+str(status)
 status,order=call('POST','/api/repair-orders',{'residentId':resident['id'],'location':'Lifecycle demo','description':marker+' water leak','category':'PLUMBING'},admin);assert status==201, 'Create failed HTTP '+str(status)
 id=order['id'];path='/api/repair-orders/'+str(id);print('CREATE HTTP 201 orderId='+str(id)+' marker='+marker,flush=True)
 proof={'orderId':id,'marker':marker,'steps':[]}
 for token,expected,label in [(None,401,'anonymous'),(residentToken,403,'resident')]:
  status,_=call('POST',path+'/complete',{'note':'unauthorized'},token);assert status==expected
  print('DENY '+label+' complete HTTP '+str(status),flush=True)
 status,_=call('POST',path+'/complete',{'note':'too early'},admin);assert status==409
 print('DENY invalid state HTTP 409',flush=True)
 steps=[('review',{'approved':True,'note':'Verified'},'APPROVED'),('assign',{'technicianId':technician['id']},'ASSIGNED'),('accept',{'technicianId':technician['id']},'ACCEPTED'),('complete',{'note':'Replaced joint'},'COMPLETED'),('acceptance',{'approved':False,'note':'Leak remains; rework required'},'ACCEPTED'),('complete',{'note':'Resealed and pressure-tested'},'COMPLETED'),('acceptance',{'approved':True,'note':'No leak; accepted'},'CLOSED')]
 for endpoint,payload,expected in steps:
  status,body=call('POST',path+'/'+endpoint,payload,admin);assert status==200 and body['status']==expected
  proof['steps'].append({'endpoint':endpoint,'status':status,'orderStatus':body['status']})
  print(endpoint.upper()+' HTTP 200 -> '+expected,flush=True)
 status,history=call('GET',path+'/history',token=admin);assert status==200
 assert [a['action'] for a in history]==['CREATE','APPROVE','ASSIGN','ACCEPT','COMPLETE','REWORK','COMPLETE','CLOSE']
 assert all(a['actor']=='admin' for a in history)
 print('HISTORY HTTP 200 | 8 records | actor=admin | chronological actions verified',flush=True)
 status,_=call('POST',path+'/complete',{'note':'repeat'},admin);assert status==409
 print('DENY complete after closure HTTP 409',flush=True)
 status,found=call('GET',path,token=admin);assert status==200 and found['status']=='CLOSED' and found['closedAt'] and found['completedAt']
 assert found['completionNote']=='Resealed and pressure-tested'
 proof.update(passed=True,history=history,finalOrder=found)
 out=ROOT/'docs/improvements/evidence';out.mkdir(parents=True,exist_ok=True)
 (out/'lifecycle-result.json').write_text(json.dumps(proof,indent=2,ensure_ascii=False))
 print('PASS: full lifecycle, rework, audit history, role denial and state protection',flush=True)
if __name__=='__main__':main()
