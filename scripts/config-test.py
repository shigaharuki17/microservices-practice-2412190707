#!/usr/bin/env python3
"""Verify actual service values, environment isolation and the real submission switch.
Always restore both original configurations; never save login bodies or JWTs.
"""
import json, os, sys, time, subprocess
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler
from urllib.error import HTTPError
import config_admin as config
import nacos_admin as nacos
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'docs/homework/week-10/evidence'
BASE = os.getenv('API_BASE_URL','http://localhost:'+os.getenv('GATEWAY_PORT','18081')).rstrip('/')
TEST = os.getenv('CONFIG_TEST_URL','http://localhost:'+os.getenv('CONFIG_TEST_PORT','8096')).rstrip('/')
OP = build_opener(ProxyHandler({}))
EVENTS = []

def http(method,path,body=None,token=None,base=BASE,internal=False):
    headers={}
    if body is not None: headers['Content-Type']='application/json'
    if token: headers['Authorization']='Bearer '+token
    if internal: headers['X-Internal-API-Key']=os.environ['INTERNAL_API_KEY']
    request=Request(base+path,method=method,headers=headers,
                    data=None if body is None else json.dumps(body).encode())
    try: response=OP.open(request,timeout=15)
    except HTTPError as error: response=error
    with response:
        raw=response.read().decode()
        return response.status, json.loads(raw) if raw else None

def require(condition,message):
    if not condition: raise RuntimeError(message)

def event(label,status,body):
    value={'case':label,'status':status,'response':body}
    EVENTS.append(value)
    print(label+' -> HTTP '+str(status)+' '+json.dumps(body,ensure_ascii=False),flush=True)

def wait_view(path,token,predicate,base=BASE,internal=False):
    for _ in range(60):
        try:
            status,body=http('GET',path,token=token,base=base,internal=internal)
            if status==200 and predicate(body): return status,body
        except (OSError,ValueError): pass
        time.sleep(1)
    raise RuntimeError('Expected configuration did not reach the service: '+path)

def identities():
    names=['community-repair-services-'+s+'-1' for s in
           ['gateway-service','repair-service','user-service','user-service-2','technician-service']]
    names+=['community-repair-config-test-technician-service-1']
    return subprocess.check_output(['docker','inspect','-f','{{.Id}} {{.State.StartedAt}}',*names],text=True).splitlines()

def set_property(content,key,value):
    lines=content.splitlines()
    return '\n'.join([line for line in lines if not line.startswith(key+'=')]+[key+'='+value])+'\n'

def run():
    require(os.environ.get('APP_ENV','dev')=='dev','Run against the dev gateway')
    wait_view('/actuator/health',None,lambda body:body.get('status')=='UP')
    status,login=http('POST','/api/auth/login',{'username':'admin','password':os.environ['DEMO_ADMIN_PASSWORD']})
    require(status==200 and login.get('role')=='ADMIN','Administrator login failed')
    admin=login['accessToken']; token=nacos.login()
    start=identities()
    print('CONFIG_TEST: dev namespace=community-repair-dev; test namespace=community-repair-test',flush=True)
    print('Group=PERSONAL_GROUP; secrets and tokens omitted',flush=True)
    for name in ['gateway','user','technician','repair']:
        status,view=wait_view('/api/admin/config/'+name,admin,lambda b:b.get('configSource')=='nacos-dev')
        require(view['environment']=='dev' and view['namespace']=='community-repair-dev','Wrong dev environment')
        if name!='gateway': require(view['actualPoolSize']==view['configuredPoolSize']==3,'Dev pool was not loaded')
        event('DEV '+name,status,view)
    status,test_view=wait_view('/api/admin/config/technician',None,
        lambda b:b.get('configSource')=='nacos-test',base=TEST,internal=True)
    require(test_view['environment']=='test' and test_view['namespace']=='community-repair-test','Wrong test environment')
    require(test_view['actualPoolSize']==test_view['configuredPoolSize']==2,'Test pool was not loaded')
    event('TEST technician',status,test_view)
    status,body=http('GET','/api/admin/config/repair')
    require(status==401,'Configuration endpoint must reject unauthenticated access')
    event('UNAUTHENTICATED CONFIG ACCESS',status,{'rejected':True})
    status,body=http('GET','/api/repair-orders',token=admin)
    require(status==200 and isinstance(body,list),'Cannot inspect order count')
    before=len(body)
    original=config.read(token,'community-repair-dev','repair-service.properties')
    test_original=config.read(token,'community-repair-test','technician-service.properties')
    require('app.repair.submissions-enabled=true' in original,'Initial submission switch must be true')
    _,dev_before=http('GET','/api/admin/config/technician',token=admin)
    changed=[]
    try:
        changed.append('test')
        config.publish(token,'community-repair-test','technician-service.properties',
            set_property(test_original,'app.service-notice','isolated test update'))
        status,body=wait_view('/api/admin/config/technician',None,
            lambda b:b.get('notice')=='isolated test update',base=TEST,internal=True)
        event('TEST ONLY UPDATE',status,body)
        status,dev_after=http('GET','/api/admin/config/technician',token=admin)
        require(dev_before==dev_after,'Test config affected the dev service')
        print('ENVIRONMENT_ISOLATION=PASS (dev unchanged)',flush=True)
        changed.append('dev')
        config.publish(token,'community-repair-dev','repair-service.properties',
            set_property(original,'app.repair.submissions-enabled','false'))
        status,body=wait_view('/api/admin/config/repair',admin,lambda b:b.get('submissionsEnabled') is False)
        event('DYNAMIC SWITCH OFF',status,body)
        request={'residentId':999999999,'location':'config verification',
                 'description':'Configuration test - never insert','category':'PLUMBING'}
        for _ in range(60):
            status,body=http('POST','/api/repair-orders',request,admin)
            if status==503 and '暂时关闭' in body.get('message',''): break
            require(status==404,'Unexpected result while waiting for policy refresh')
            time.sleep(1)
        require(status==503 and '暂时关闭' in body.get('message',''),'Closed switch did not stop submission')
        event('SUBMISSION REJECTED BEFORE DEPENDENCY CALL',status,body)
        status,orders=http('GET','/api/repair-orders',token=admin)
        require(status==200 and len(orders)==before,'Disabled submission inserted an order')
    finally:
        # Restore exact original contents even when a check fails.
        errors=[]
        for label,namespace,data_id,content in [
            ('dev','community-repair-dev','repair-service.properties',original),
            ('test','community-repair-test','technician-service.properties',test_original)]:
            if label in changed:
                try: config.publish(token,namespace,data_id,content)
                except Exception: errors.append(label)
        require(not errors,'Configuration restoration failed: '+','.join(errors))
    status,body=wait_view('/api/admin/config/repair',admin,lambda b:b.get('submissionsEnabled') is True)
    event('DYNAMIC SWITCH RESTORED',status,body)
    wait_view('/api/admin/config/technician',None,lambda b:b.get('notice')==test_view['notice'],base=TEST,internal=True)
    # An intentionally nonexistent resident proves normal dependency validation resumes without adding data.
    for _ in range(60):
        status,body=http('POST','/api/repair-orders',request,admin)
        if status==404: break
        require(status==503,'Unexpected result during recovery'); time.sleep(1)
    require(status==404,'Restored switch did not resume resident validation')
    event('RESUMED RESIDENT VALIDATION (nonexistent ID)',status,body)
    status,orders=http('GET','/api/repair-orders',token=admin)
    require(status==200 and len(orders)==before,'Order count changed')
    require(start==identities(),'A service restarted during configuration verification')
    print('ORDER_COUNT_UNCHANGED='+str(before),flush=True)
    print('NO_RESTART=PASS; CONFIG_RESTORE=PASS; CONFIG_TEST=PASS',flush=True)
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'config-verification.json').write_text(json.dumps(
        {'passed':True,'cases':EVENTS,'orderCountBefore':before,'orderCountAfter':len(orders),
         'sameContainersAndStartedAt':True,'restored':True,
         'verifiedAt':time.strftime('%Y-%m-%dT%H:%M:%S%z')},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
if __name__=='__main__':
    try: run()
    except Exception as error:
        print('CONFIG_TEST=FAIL; '+type(error).__name__+'; '+str(error) if isinstance(error,RuntimeError) else 'CONFIG_TEST=FAIL; '+type(error).__name__,file=sys.stderr)
        sys.exit(1)
