"""不啟動網路：驗證閘道處理函式；不能取代 verify.py 整合測試。"""
import json
import os
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from starlette.requests import Request
from fastapi import HTTPException
from pydantic import ValidationError

results=[]
def check(name, ok):
    results.append({'test':name,'passed':bool(ok)})
    print(('PASS' if ok else 'FAIL')+' | '+name)
with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(AMR_OPERATOR_KEY='test-only-'+'a'*40, AMR_AUDIT=tmp+'/audit.jsonl',ROBOT_SOCKET=tmp+'/robot.sock')
    import gateway, robot
    class LocalAdapter:
        def call(self, method, path, payload=None):
            return robot.status() if method=='GET' else robot.mission(robot.Mission(**payload))
    gateway.robot=LocalAdapter()
    def req(value=None):
        return Request({'type':'http','headers':[] if value is None else [(b'x-api-key',value.encode())]})
    before=robot.status()
    for name,key in [('missing_key',None),('wrong_key','wrong')]:
        try:
            gateway.authenticated(req(key)); passed=False
        except HTTPException as e:
            passed=e.status_code==401
        check(name,passed and robot.status()==before)
    gateway.authenticated(req(os.environ['AMR_OPERATOR_KEY']))
    out=gateway.mission(gateway.Mission(destination='Patrol Gate B'))
    check('forwarding_and_revision',out['mission']=='Patrol Gate B' and out['revision']==before['revision']+1)
    try:
        gateway.Mission(destination='A',extra='B'); valid=False
    except ValidationError:
        valid=True
    check('extra_fields_rejected',valid)
    try:
        gateway.Mission(destination=''); valid=False
    except ValidationError:
        valid=True
    check('empty_destination_rejected',valid)
    events=gateway.events()
    check('audit_events', [x['event'] for x in events]==['mission_forwarded','authentication_denied','authentication_denied'])
    check('no_key_in_audit',os.environ['AMR_OPERATOR_KEY'] not in Path(os.environ['AMR_AUDIT']).read_text())
    class Offline:
        def call(self,*args): raise ConnectionError('offline')
    gateway.robot=Offline()
    try:
        gateway.mission(gateway.Mission(destination='Gate C')); valid=False
    except HTTPException as e:
        valid=e.status_code==503
    check('offline_returns_503',valid)
report={'time_utc':datetime.now(timezone.utc).isoformat(),'scope':'Direct Python function tests with local adapter; no HTTP, dependency wiring, socket, browser or network isolation verification','results':results,'all_passed':all(x['passed'] for x in results)}
Path(__file__).with_name('evidence').joinpath('logic_results.json').write_text(json.dumps(report,indent=2))
raise SystemExit(0 if report['all_passed'] else 1)
