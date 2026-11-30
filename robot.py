"""模拟廠商 API：無內建鑑別，只由 Unix socket 提供服務。"""
from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict
app = FastAPI(title="Simulated robot", docs_url=None, redoc_url=None)
robot = {"id": "SIM-AMR-001", "mission": "Charging Station", "revision": 0}
class Mission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    destination: str
@app.get("/status")
def status():
    return dict(robot)
@app.post("/mission")
def mission(data: Mission):
    robot.update(mission=data.destination, revision=robot["revision"] + 1)
    return dict(robot)
