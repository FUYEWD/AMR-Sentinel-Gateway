# AMR Sentinel — 派工 API 防護入口

**Phase A / 本機概念驗證原型， ** 為缺少呼叫者驗證的派工 API 增設獨立入口：驗證憑證、轉送合法請求、記錄攔截事件。不是實機入侵成果，也不宣稱直接移植至任意廠商。

## 問題背景

作者曾參與機器人場域部署，依作者描述，同區網另一台電腦只要取得 API 呼叫方式，就能不帶帳密或 Key 派工。此經驗是需求來源，未在本專案重新驗證原廠系統；不公開廠商或機場識別資訊。

## 第一版架構

```mermaid
flowchart TD
    A[瀏覽器／測試用戶端] --> B[防護入口 127.0.0.1:8090]
    B --> C{憑證正確？}
    C -->|否| D[401 拒絕並記錄]
    C -->|是| E[RobotAdapter]
    E --> F[本機 Unix socket]
    F --> G[模擬機器人 API]
    B --> H[受保護的事件查詢]
```

模擬後端沒有 TCP listener，只有位於權限 0700 目錄下的 Unix socket。這是本機示範的網路入口限制，不代表已完成 VLAN、防火牆或實機網路驗證。與執行者同帳號的程序及 root 仍可直接使用 socket；它們不在本版威脅模型內。

防護與模擬器分成獨立程序。`adapter.py` 是替換廠商介面的接點；不是已驗證的通用驅動。模擬器只變更 mission 與 revision，沒有位置、導航或實體運動。

## Kali / WSL 快速啟動

需要 Linux（含 Kali WSL）、Python 3.10+，第一次需能下載 Python 套件。與舊 `~/AMR-Sentinel` 分開存放。

```bash
cd ~/amr-sentinel-gateway
bash start.sh
```

Windows 瀏覽器打開 `http://localhost:8090`。另開 Kali 終端機：

```bash
cd ~/amr-sentinel-gateway
cat .runtime/operator.key
```

把隨機產生的本機示範 Key 貼入網頁。Key 不會放進 ZIP、GitHub 或瀏覽器 localStorage。按 Ctrl+C 停止。若系統異常中止造成殘留 socket，先確認沒有其他示範程序運作，再移除 `.runtime/robot.sock`。

## 三分鐘展示

1. 連線取得目前 mission 與 revision。
2. 按「模擬無憑證派工」：應出現 401，revision 不變，事件顯示 authentication_denied。
3. 按「模擬錯誤憑證」：同樣拒絕。
4. 按「帶有效憑證派工」：應出現 200，mission 更新，revision 加一。
5. 展示最近事件，說明 Key 沒有被寫進日誌。
6. 展示整合測試報告中的「後端沒有 TCP listener」結果。此項要在 Kali 實際跑過才能宣稱通過。

**A 階段有效 Key 仍能派往 Passenger Zone。** 這是明確限制：身分憑證不等於細緻授權。B 階段才規劃角色、合法目的地與區域權限，尚未實作。

## 測試與證據

在另一個終端機執行：

```bash
cd ~/amr-sentinel-gateway
.venv/bin/python verify.py
```

它另起臨時測試實例，不更改目前展示實例；報告寫入 `evidence/verification.json`。10 項包含無 Key／錯 Key 拒絕且狀態不變、正常派工、錯誤格式拒絕、日誌存取控制、不記錄 Key、Linux 程序沒有 TCP listener、socket 目錄權限、A 階段授權限制、後端停機回應 503。其中「A 階段限制」通過表示成功記錄限制，不能算作已防住該風險。

`test_logic.py` 是不啟動網路的函式測試，可執行 `.venv/bin/python test_logic.py`。

| 證據 | 狀態 |
| --- | --- |
| 舊版 main.py 防護切換與四項測試 | 使用者先前提供截圖顯示通過；不等於本版本通過 |
| 新版 8 項函式測試 | 助理環境通過，見 evidence/logic_results.json |
| Python 語法編譯 | 助理環境通過 |
| 新版 HTTP／socket 整合測試 | 助理環境禁止 AF_UNIX，尚待使用者 Kali 執行 |
| 介面瀏覽器驗收 | 尚待使用者本機確認 |
| 實體機器人／廠商整合 | 未執行 |

## 移植前提與限制

- 必須取得測試授權與廠商 API 文件，修改 adapter 的路徑、資料格式、回應與錯誤處理。
- 實機若仍直接開放 API，攻擊者可繞過閘道；須以廠商設定、ACL 或網段隔離，讓後端只接受防護入口。Unix socket 是本機模擬方案，不是對廠商硬體的通用修補。
- 目前入口綁定 localhost，沒有實作 TLS；不能直接將 HTTP + Key 公開到區網或網際網路。實際部署需 TLS、憑證生命週期與部署審查。
- 只有一個操作員 Key，沒有個人身分、角色授權、撤銷／輪替、重放防護或限流。
- JSONL 日誌不是防竄改日誌，沒有輪替，僅做低流量示範。無效 schema 的 422 尚未記錄為稽核事件。
- 後端只存於記憶體，單一 worker；沒有持久化、併發派工保證。上游逾時可能已執行，503 只表示結果未確認；未實作冪等與重試。
- 不提供機器人物理安全保證，安全停機與避障仍須獨立設計。

## 檔案

| 檔案 | 用途 |
| --- | --- |
| gateway.py | 憑證驗證、指令轉送與事件紀錄 |
| adapter.py | 模擬後端轉接，可替換但待實機驗證 |
| robot.py | 無內建鑑別的模擬派工 API |
| dashboard.html | 簡單操作與觀察介面 |
| run_demo.py / start.sh | 生成本機 Key、啟動與清理程序 |
| verify.py | 獨立程序整合驗證 |
| test_logic.py | 函式層測試 |
| TEACHER_BRIEF.md | 給老師的專案說明與討論問題 |

## 貢獻與學習界線

作者提供場域需求、決定方向，已操作舊版基準測試。本包程式、測試與文件由 AI 協助產生；新版本機驗收與獨立解釋能力仍須逐項確認，不將 AI 生成量等同個人熟練度。

## 技術依據

- [OWASP Authentication Testing](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/04-Authentication_Testing/04-Testing_for_Bypassing_Authentication_Schema/)
- [OWASP Authorization Regression Testing](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Regression_Testing_Cheat_Sheet.html)
- [Uvicorn Unix socket 設定](https://uvicorn.dev/settings/)
- [HTTPX Unix socket transport](https://www.python-httpx.org/advanced/transports/)

這些來源支持所用方法；不代表 OWASP 或廠商認證本作品。

## 上傳 GitHub

在自己帳號建立 `amr-sentinel-gateway` 儲存庫，將本目錄程式、文件、requirements.txt、.gitignore 與 evidence 上傳。不要上傳 `.runtime`、`.venv`、任何 `.key` 或真實公司資料。ZIP 不會包含執行時秘密。

先在 Kali 跑完 verify.py，再把產生的 verification.json 放入 evidence。README 的驗收狀態依實際結果更新，不預填通過。

## Local Verification — 2026-11-30

Environment:
- Windows WSL 2 / Kali Linux
- Python 3.13.15
- FastAPI 0.141.1
- Uvicorn 0.52.1
- HTTPX 0.28.1

Test results:
- Logic tests: 8/8 passed
- Integration tests: 10/10 passed
- Total: 18/18 passed

The dashboard was also manually verified for
authenticated mission forwarding, invalid
credential rejection, and audit logging.

This project is a local cybersecurity proof
of concept, not a production-ready security
solution or a physical AMR integration.

