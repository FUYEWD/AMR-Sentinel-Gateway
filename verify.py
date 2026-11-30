"""以獨立程序執行真實 HTTP / Unix socket 整合測試，不碰使用者示範實例。"""
import json
import os
import platform
import socket
import tempfile
from datetime import datetime, timezone
from pathlib import Path
import httpx
from run_demo import start, stop, ROOT

results = []
def check(name, passed, evidence):
    results.append({'test': name, 'passed': bool(passed), 'evidence': evidence})
    print(('PASS' if passed else 'FAIL') + ' | ' + name)

def tcp_listeners(pid):
    inodes = set()
    for fd in Path(f'/proc/{pid}/fd').iterdir():
        try:
            value = os.readlink(fd)
            if value.startswith('socket:['):
                inodes.add(value[8:-1])
        except FileNotFoundError:
            pass
    found = []
    for name in ('tcp', 'tcp6'):
        for row in Path(f'/proc/{pid}/net/{name}').read_text().splitlines()[1:]:
            fields = row.split()
            if fields[3] == '0A' and fields[9] in inodes:
                found.append(fields[1])
    return found

with tempfile.TemporaryDirectory(prefix='amr-') as tmp:
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    procs, env, log = start(port, tmp)
    try:
        with httpx.Client(base_url=f'http://127.0.0.1:{port}', trust_env=False, timeout=5) as c:
            auth = {'x-api-key': env['AMR_OPERATOR_KEY']}
            before = c.get('/api/status', headers=auth).json()
            for name, headers in [('missing_key', {}), ('wrong_key', {'x-api-key':'wrong'})]:
                r = c.post('/api/mission', headers=headers, json={'destination':'Passenger Zone'})
                after = c.get('/api/status', headers=auth).json()
                check(name, r.status_code == 401 and before == after,
                      {'status':r.status_code, 'before':before, 'after':after})
            r = c.post('/api/mission', headers=auth, json={'destination':'Patrol Gate B'})
            after = c.get('/api/status', headers=auth).json()
            check('valid_command_forwarded', r.status_code==200 and after['mission']=='Patrol Gate B'
                  and after['revision']==before['revision']+1, {'status':r.status_code,'after':after})
            before = after
            r = c.post('/api/mission', headers=auth, json={'destination':'Gate C','unexpected':'field'})
            after = c.get('/api/status', headers=auth).json()
            check('invalid_schema_no_mutation',r.status_code==422 and after==before,{'status':r.status_code,'after':after})
            r = c.get('/api/events')
            check('audit_requires_auth',r.status_code==401,{'status':r.status_code})
            rows = c.get('/api/events',headers=auth).json()
            content = Path(env['AMR_AUDIT']).read_text()
            check('audit_records_without_credentials',sum(x['event']=='authentication_denied' for x in rows)>=3
                  and any(x['event']=='mission_forwarded' for x in rows)
                  and env['AMR_OPERATOR_KEY'] not in content, {'events':[x['event'] for x in rows]})
            listeners = tcp_listeners(procs[0].pid)
            check('robot_has_no_tcp_listener', listeners==[], {'robot_process_tcp_listeners':listeners,
                  'method':'Linux /proc PID socket inode mapping; IPv4 and IPv6'})
            mode = oct(Path(tmp).stat().st_mode & 0o777)
            check('socket_directory_private',mode=='0o700',{'directory_permissions':mode,
                  'scope':'same-user and root are trusted; not isolated from them'})
            # A 階段的明確邊界：有效憑證不代表有區域授權。
            r = c.post('/api/mission',headers=auth,json={'destination':'Passenger Zone'})
            check('phase_A_scope_documented',r.status_code==200,{'status':r.status_code,
                  'meaning':'Known limitation: valid credential can still command Passenger Zone'})
            procs[0].terminate(); procs[0].wait(timeout=5)
            r = c.post('/api/mission',headers=auth,json={'destination':'Gate D'})
            check('backend_down_not_reported_as_success',r.status_code==503,{'status':r.status_code,'body':r.json()})
    finally:
        stop(procs,env); log.close()
report = {'time_utc':datetime.now(timezone.utc).isoformat(), 'environment':platform.platform(),
          'execution':'Assistant Linux environment; not yet run on user Kali or real hardware',
          'results':results,'all_passed':all(r['passed'] for r in results)}
(ROOT/'evidence'/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
raise SystemExit(0 if report['all_passed'] else 1)
