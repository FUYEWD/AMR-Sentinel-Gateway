"""Linux / Kali WSL 本機示範；Ctrl+C 清理子程序。"""
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parent

def start(port=8090, runtime=None):
    directory = Path(runtime) if runtime else ROOT / ".runtime"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory.chmod(0o700)
    keyfile = directory / "operator.key"
    if not keyfile.exists():
        fd = os.open(keyfile, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_hex(32))
    keyfile.chmod(0o600)
    env = dict(os.environ, AMR_OPERATOR_KEY=keyfile.read_text().strip(),
               ROBOT_SOCKET=str(directory / "robot.sock"), AMR_AUDIT=str(directory / "audit.jsonl"))
    if Path(env["ROBOT_SOCKET"]).exists():
        raise RuntimeError("Existing robot.sock: stop the previous demo before restarting")
    procs = []
    try:
        log = (directory / "server.log").open("w")
        def launch(args):
            proc = subprocess.Popen([sys.executable, "-m", "uvicorn"] + args,
                cwd=ROOT, env=env, stdout=log, stderr=log, umask=0o077)
            procs.append(proc)
        launch(["robot:app", "--uds", env["ROBOT_SOCKET"], "--no-access-log"])
        for _ in range(60):
            if procs[0].poll() is not None:
                raise RuntimeError("Robot failed; inspect server.log")
            try:
                transport = httpx.HTTPTransport(uds=env["ROBOT_SOCKET"])
                with httpx.Client(transport=transport) as c:
                    if c.get("http://robot/status").status_code == 200:
                        break
            except httpx.HTTPError:
                time.sleep(.1)
        else:
            raise RuntimeError("Robot startup timeout")
        launch(["gateway:app", "--host", "127.0.0.1", "--port", str(port), "--no-access-log"])
        for _ in range(60):
            if procs[1].poll() is not None:
                raise RuntimeError("Gateway failed; port may be occupied; inspect server.log")
            try:
                with httpx.Client(trust_env=False, timeout=1) as c:
                    if c.get(f"http://127.0.0.1:{port}/health").status_code == 200:
                        return procs, env, log
            except httpx.HTTPError:
                pass
            time.sleep(.1)
        raise RuntimeError("Gateway startup timeout")
    except BaseException:
        stop(procs, env)
        raise

def stop(procs, env):
    for proc in reversed(procs):
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    Path(env["ROBOT_SOCKET"]).unlink(missing_ok=True)

if __name__ == "__main__":
    procs, env, log = start()
    print("Open http://localhost:8090", flush=True)
    print("Read demo key in a second terminal: cat .runtime/operator.key", flush=True)
    print("Ctrl+C to stop. Robot has no TCP listener.", flush=True)
    try:
        while all(p.poll() is None for p in procs):
            time.sleep(.5)
    except KeyboardInterrupt:
        pass
    finally:
        stop(procs, env)
        log.close()
