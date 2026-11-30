import json
import os
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from adapter import RobotAdapter

KEY = os.environ["AMR_OPERATOR_KEY"]
if len(KEY) < 32:
    raise RuntimeError("AMR_OPERATOR_KEY must be at least 32 characters")
AUDIT = Path(os.environ["AMR_AUDIT"])
lock = threading.Lock()
robot = RobotAdapter()
app = FastAPI(title="AMR Sentinel Gateway", docs_url=None, redoc_url=None)

# 鑑別先於指令處理；日誌不儲存 Key 或完整請求。
def audit(event, code):
    item = {"time": datetime.now(timezone.utc).isoformat(), "event": event, "code": code}
    with lock:
        with AUDIT.open("a", encoding="utf-8") as f:
            f.write(json.dumps(item) + "\n")

def authenticated(request: Request):
    value = request.headers.get("x-api-key", "")
    if not secrets.compare_digest(value.encode(), KEY.encode()):
        audit("authentication_denied", 401)
        raise HTTPException(401, "Missing or invalid credential")

def call_robot(method, path, payload=None):
    try:
        return robot.call(method, path, payload)
    except Exception:
        audit("upstream_unavailable", 503)
        raise HTTPException(503, "Robot unavailable; command not confirmed")

class Mission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    destination: str = Field(min_length=1, max_length=80)

@app.get("/")
def index():
    return FileResponse(Path(__file__).with_name("dashboard.html"))
@app.get("/health")
def health():
    return {"gateway": "ready"}
@app.get("/api/status", dependencies=[Depends(authenticated)])
def status():
    return call_robot("GET", "/status")
@app.post("/api/mission", dependencies=[Depends(authenticated)])
def mission(data: Mission):
    # A 階段只驗證憑證，不聲稱已實作 B 的角色/區域授權。
    result = call_robot("POST", "/mission", data.model_dump())
    audit("mission_forwarded", 200)
    return result
@app.get("/api/events", dependencies=[Depends(authenticated)])
def events():
    with lock:
        rows = AUDIT.read_text().splitlines() if AUDIT.exists() else []
    return [json.loads(row) for row in rows[-100:]][::-1]
