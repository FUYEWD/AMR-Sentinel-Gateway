"""廠商轉接邊界；目前只實作本機模擬器，非通用廠商支援。"""
import os
import httpx
class RobotAdapter:
    def call(self, method, path, payload=None):
        transport = httpx.HTTPTransport(uds=os.environ["ROBOT_SOCKET"])
        with httpx.Client(transport=transport, base_url="http://robot", timeout=3) as client:
            result = client.request(method, path, json=payload)
            result.raise_for_status()
            return result.json()
