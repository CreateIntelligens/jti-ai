# ai360 km - AI 對話與知識庫平台

ai360 km 是一個以 FastAPI、React/Vite、Google Gemini 和 self-hosted RAG 組成的多應用對話平台。現行應用包含 **JTI 活動助理**、**HCIoT 醫院衛教助理**、**ESG 永續測驗助理**，以及可綁定任意知識庫的 **通用 OpenAI-compatible API**。

系統主資料庫為 AWS VPC 內的自架 MongoDB（2026-11 起取代 AWS DocumentDB；Atlas 作為啟動時備援），保存知識庫與 session/log 資料，使用 EmbeddingGemma 2（`google/embeddinggemma-2`）embedding gateway 產生向量並寫入 LanceDB 做檢索，再由 Gemini 產生最後回答。Embedding gateway 可由本專案 Compose profile 啟動，也可指向 openVman 共用服務。

## 功能特色

- **多應用模式**：JTI、HCIoT、ESG 與通用知識庫聊天共用後端基礎設施（Managed App Runtime），但各自保有 session、prompt、TTS 與知識庫邏輯。新增應用只需註冊 runtime config，無需重複實作底層。
- **ESG App Tier**：ESG 永續測驗助理，含獨立測驗題庫與 per-app quiz seeding，與 JTI 共用 Managed App Runtime。
- **Self-hosted RAG**：透過 HTTP embedding gateway 使用 sentence-transformers + EmbeddingGemma 2（768 維），LanceDB 做主要檢索，MongoDB 做知識庫與向量備份。Client 每次請求都釘死 identity（查詢 `search_query`、文件 `document` 並帶 topic 標題），並驗證回傳的 model、identity、維度、正規化與 input semantics。LanceDB 表名依模型與維度推導，換模型會自動在新表重建。
- **自動索引同步**：服務啟動時背景 backfill JTI/HCIoT/ESG 中英知識庫；知識庫上傳、更新、刪除時會排程同步到 RAG。
- **通用知識庫 per-store 多租戶**：通用知識庫（文件、圖片、topic/Q&A）全面改為以 `store_name` 為鍵的多租戶架構，各 store 資料完全隔離，RAG reindex 支援 per-store 粒度。
- **知識庫管理**：支援上傳、線上預覽、下載、編輯與刪除 TXT、Markdown、CSV、DOCX 等文件。權限採 scope 隔離：super_admin / admin 可跨應用管理，一般 user 則可管理自己 scope 所屬應用的知識庫（檔案、圖片、主題），但碰不到其他應用。
- **HCIoT 文件通道**：HCIoT 可上傳一般文件知識（非 Q&A），不掛 topic，走獨立的 `hciot_doc_knowledge` RAG 池。
- **HCIoT 題目顯示控制**：topic 預設問題可逐題隱藏；隱藏只影響前端問題 chips，不影響 RAG 知識檢索。
- **Session 與歷史紀錄**：MongoDB 持久化 session、conversation logs、分頁查詢、匯出、批次刪除與 rollback 重建。對話歷史開放給已登入 user 讀取/匯出（只看自己應用），刪除維持 admin。
- **Prompt 與 API Key 管理**：可管理各應用 prompt/runtime settings。對外 API key 由 admin 發行並綁定知識庫，採 Fernet 加密儲存可事後查看/複製；一般 user 唯讀，只看得到自己可見知識庫的 key。
- **OpenAI-compatible API**：提供 `/v1/chat/completions`，會先查本地 RAG，再呼叫 Gemini 產生回答。
- **TTS 語音**：背景 job 產生語音並以檔案快取；中文會先走 `NORMALIZE_API_URL`，失敗或未設定時 fallback 到本地 regex + OpenCC 流程。
- **MongoDB 主庫 + Atlas 備援**：主庫不可用時啟動自動 fallback 到 Atlas。可由 super_admin 在前端觸發主庫 → Atlas 同步（JTI/HCIoT/ESG 同步自身、General 全域），或災後反向把 Atlas 資料補回主庫（衝突以主庫為準）。詳見 `scripts/README_db_sync.md`。
- **單一入口**：Docker Compose 只對外暴露 `${PORT}`，frontend container 內的 nginx 會代理 API 與前端頁面。

## 系統架構

```text
Browser
  |
  v
Frontend container
  - nginx listens on ${PORT}
  - proxies /api, /v1, /docs, /health to backend
  - serves the built frontend (vite build) as static files
  |
  v
FastAPI backend
  - JTI runtime, quiz, prompt, knowledge APIs
  - HCIoT runtime, topic, image, prompt, knowledge APIs
  - ESG runtime, quiz, prompt, knowledge APIs
  - General chat, per-store topics/images/knowledge, prompt, API key APIs
  - OpenAI-compatible /v1/chat/completions
  |
  +--> Gemini API             answer generation
  +--> EmbeddingGemma 2 gateway (local profile or shared openVman edge)
  +--> LanceDB                local vector search
  +--> MongoDB (primary)      sessions, logs, knowledge stores, image store, vector backup
  +--> Atlas (fallback)       startup fallback when primary unreachable
  +--> TTS API                background audio generation
```

## 快速開始

### 1. 環境需求

- Docker 與 Docker Compose
- Google Gemini API key，可設定多把
- MongoDB，Atlas 或自架皆可
- 只有啟用本地 `embedding` profile 時才需要 NVIDIA GPU + nvidia-container-toolkit；指向共用 gateway 的 consumer 不需要本地 GPU

### 2. 設定環境變數

```bash
cp .env.example .env
```

至少需要設定：

```env
GEMINI_API_KEYS=your_key_1,your_key_2
GEMINI_MODEL_NAME=gemini-3.1-flash-lite
MONGODB_URI=mongodb+srv://...
ADMIN_API_KEY=your_admin_key
PORT=8008

# 對外 API Key 加密金鑰 (Fernet)，供事後查看/複製已發行的 sk-xxx
# 產生：python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
API_ENCRYPTION_KEY=your_fernet_key
```

`gemini-3.1-flash-lite` 是穩定 model id；若要測試 preview model，可自行把 `GEMINI_MODEL_NAME` 改成當前可用的 preview id。

稽核紀錄存於 `system_config.audit_logs`，並寫入 bind-mounted
`logs/shared/app.log`；可由 super_admin 查詢 `GET /api/admin/audit-logs`。
`AUDIT_TRUSTED_PROXY_HOPS` 預設 `1`：本專案 nginx 直接代理到 backend，
Vite 不代理 API。將 socket peer 接在轉送鏈最右側，向左略過指定數目的
可信代理後取來源；不採信任意最左值。XFF 優先，其次 Forwarded、X-Real-IP；
值缺少或無效則回到 peer。直連部署設 `0`，增加代理時依實際部署調整。
跳數設定僅適用於 backend 只能由指定代理存取的部署；應在入口限制直接存取。
稽核只解析請求標頭，不修改 uvicorn 設定或既有請求處理。`peer_ip` 保留
ASGI request.client.host；若伺服器先前已改寫此值，稽核不還原或再改寫它。
Mongo 與共享檔案寫入均在背景佇列處理，失敗只記 warning，不影響原 API。
佇列滿或程序退出時，未完成的紀錄可能遺失；共用檔案沿用既有保留設定。
RAG 稽核記錄接受請求的結果，不改動既有背景工作流程。

常用選配：

```env
# Audit
AUDIT_TRUSTED_PROXY_HOPS=1

# TTS
TTS_API_URL=http://10.9.0.35:8001/tts_stream
NORMALIZE_API_URL=http://10.9.0.35:8956/normalize
JTI_TTS_CHARACTER=hayley
HCIOT_TTS_CHARACTER=healthy2

# RAG
COMPOSE_PROFILES=embedding
EMBEDDING_EXPECTED_MODEL=google/embeddinggemma-2
EMBEDDING_EXPECTED_DIMENSION=768
LANCEDB_PATH=data/shared/lancedb
RAG_DISTANCE_THRESHOLD=0.85
# 排第一的引用距離低於此值才附圖片／連結（依 embedding 模型校正）
RAG_IMAGE_MAX_DISTANCE=0.27

# Frontend page gate for restricted hosts
VITE_PUBLIC_ALLOWED_PAGES=jti,hciot
VITE_PUBLIC_RESTRICTED_HOSTS=example.com
```

Embedding 有兩種模式，不可同時依賴本地與共用服務：

```env
# 本地 gateway（.env.example 預設）
COMPOSE_PROFILES=embedding

# 或使用 openVman edge；不啟用本地 embedding profile
COMPOSE_PROFILES=
EMBEDDING_SERVICE_URL=https://openvman.example.com/api/embedding
EMBEDDING_SERVICE_TOKEN=replace-with-openvman-embedding-token
```

`EMBEDDING_SERVICE_URL` 指向 gateway 的 base path（client 直接 POST 在這個路徑），不要加尾端 `/embed`。內部 Docker 網路也可設為 `http://embedding:8009`。若設定外部 URL，Compose 不會強制啟動或等待本地 embedding container。

### 3. 啟動服務

```bash
# 本地 embedding 模式才需要先單獨完成這個 GPU image build；外部模式跳過。
docker compose build embedding

# 不要與上述 GPU build 並行。
docker compose build backend frontend db-tunnel
docker compose up -d
```

啟用本地 `embedding` profile 時，首次啟動會從 Hugging Face 下載 EmbeddingGemma 2（revision 釘死）到 `./.hf_cache`。Backend 會在背景索引 MongoDB 中的知識庫到 `./data/shared/lancedb`；更換 embedding 模型的步驟見 [docs/embedding-model-cutover.md](docs/embedding-model-cutover.md)。共用 gateway 不可用或首次索引尚未完成時，RAG 相關回應可能暫時沒有檢索結果。

常用入口：

- JTI: http://localhost:8008/jti
- HCIoT: http://localhost:8008/hciot
- API docs: http://localhost:8008/docs
- Health check: http://localhost:8008/health

frontend container 只用 nginx（以非 root 的 nginx 使用者執行）送 `vite build` 產出的靜態檔，image 裡沒有 Node 也沒有 Vite dev server。frontend 設了 `pull_policy: build`，每次 `docker compose up` 都會先 build。`VITE_*` 變數在 build 時寫進 bundle：改了 `.env` 的 `VITE_*` 要重新 `docker compose build frontend` 再 `up -d frontend`，只重啟容器不會生效。build 時可帶 `VITE_APP_VERSION=$(git rev-parse --short HEAD)`，前端的新版提示才有版本可比對（沒帶就是 `dev`）。

本機要用 Vite HMR 開發時疊上 dev override（原始碼由 volume 掛入）：

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build frontend
```

Vite dev server 能讀到容器內任意檔案，不要在對外的主機上使用 dev override。

## 相關文件

- [第三方開源軟體清單](docs/第三方開源軟體清單.md)
- [第三方開源授權與聲明](docs/第三方開源授權與聲明.md)

## 專案結構

```text
ai360-km/
├── app/
│   ├── main.py                         # FastAPI app、lifespan、health、OpenAI-compatible API
│   ├── deps.py                         # Gemini、prompt、session、TTS manager 初始化
│   ├── api_keys.py                     # API key 建立與驗證
│   ├── auth.py                         # Admin / bearer auth
│   ├── prompts.py                      # Prompt manager
│   ├── routers/
│   │   ├── general/                    # 通用 chat、per-store topics/images/knowledge、prompt、API key
│   │   ├── jti/                        # JTI chat、quiz、quiz-bank、prompt、knowledge
│   │   ├── hciot/                      # HCIoT chat、topic、image、prompt、knowledge
│   │   ├── esg/                        # ESG chat、quiz、quiz-bank、prompt、knowledge
│   │   └── _shared/                    # 共用 persona router factory
│   ├── services/
│   │   ├── embedding/                  # embedding gateway HTTP client
│   │   ├── rag/                        # chunker、retrieval pipeline、batch backfill、document RAG service
│   │   ├── vector_store/               # LanceDB primary store、MongoDB vector backup
│   │   ├── session/                    # session managers and factories
│   │   ├── logging/                    # conversation loggers
│   │   ├── db_sync/                    # 主庫 ↔ Atlas 同步核心（forward/reverse，CLI 與 API 共用）
│   │   ├── general/                    # General managed-app runtime、per-store topic/image/knowledge stores
│   │   ├── jti/                        # JTI agent、quiz、knowledge、TTS glue
│   │   ├── hciot/                      # HCIoT agent、topic/image/knowledge stores、TTS glue
│   │   ├── esg/                        # ESG agent、quiz、knowledge、TTS glue
│   │   ├── tts_jobs.py                 # shared background TTS job cache
│   │   └── tts_text.py                 # zh TTS normalization helpers
│   ├── tools/jti/                      # quiz tool definitions and executor
│   └── schemas/
├── frontend/
│   ├── src/pages/                      # Jti、Hciot pages
│   ├── src/components/                 # shared UI, settings, history, app-specific panels
│   ├── src/services/api/               # typed API clients
│   └── tests/                          # frontend test files
├── tests/                              # backend unit/integration tests
├── docker/                             # backend/frontend Dockerfiles and nginx template
├── data/                               # LanceDB vector data and TTS cache
├── docs/                               # current docs and archived plans when present
├── docker-compose.yml
├── .env.example
└── CHANGELOG.md
```

## 主要 API

Runtime:

- `POST /api/jti/chat/start`, `POST /api/jti/chat/message`
- `POST /api/hciot/chat/start`, `POST /api/hciot/chat/message`
- `POST /api/esg/chat/start`, `POST /api/esg/chat/message`
- `POST /api/jti/quiz/start`, `POST /api/jti/quiz/pause`
- `POST /api/esg/quiz/start`, `POST /api/esg/quiz/pause`
- `GET /api/hciot/topics/{lang}`, `GET /api/hciot/topics/{lang}/all`
- `GET /api/general/stores/{store_name}/topics/{lang}`
- `GET /api/hciot/images/{image_id}`, `GET /api/general/stores/{store_name}/images/{image_id}`
- `POST /v1/chat/completions`

Admin:

- `GET /api/jti-admin/conversations`, `GET /api/hciot-admin/conversations`, `GET /api/esg-admin/conversations`（讀取/匯出開放給該應用的 user；刪除限 admin）
- `GET/POST/PUT/DELETE /api/jti-admin/knowledge/...`
- `GET/POST/PUT/DELETE /api/hciot-admin/knowledge/...`
- `GET/POST/PUT/DELETE /api/esg-admin/knowledge/...`
- `GET/POST/PUT/DELETE /api/hciot-admin/images/...`
- `POST/PUT/DELETE /api/hciot-admin/topics/...`
- `GET/POST/PUT/DELETE /api/jti-admin/quiz-bank/...`
- `GET/POST/PUT/DELETE /api/esg-admin/quiz-bank/...`
- `GET/POST/PUT/DELETE /api/general/stores/{store_name}/knowledge/...`
- `GET/POST/PUT/DELETE /api/general/stores/{store_name}/topics/...`
- `GET/POST/PUT/DELETE /api/general/stores/{store_name}/images/...`
- `POST /api/admin/rag/reindex`（支援 per-store 粒度）
- `GET /api/admin/rag/audit`（檢查這台的 LanceDB 是否與共用 Mongo 一致）
- `POST /api/admin/db-sync`（主庫 ↔ Atlas 同步，限 super_admin）
- `GET/POST/PUT/DELETE /api/keys`

完整 request/response schema 請看 `/docs`。

## 知識庫與 RAG 流程

1. Admin API 或前端工作台把知識庫文件寫入 MongoDB。
2. 上傳、更新、刪除會排程同步到 RAG；服務啟動時也會背景掃描 JTI/HCIoT 的 `zh`、`en` 知識庫。
3. Q&A CSV 以 row 為 chunk，並會保留 `img` 欄位解析出的 `image_id` 與 `url`。
4. HCIoT 一般文件知識（非 Q&A）會走 `DocumentRagService`，用較大的 semantic chunks 寫入 `{app}_doc_knowledge`，不掛 topic、不產生預設問題。
5. EmbeddingGemma 2 產生 embedding 後寫入 LanceDB（表名依模型推導，例如 `knowledge_embeddinggemma_2_768`）。
6. Chat 或 `/v1/chat/completions` 查詢時會依 `language`、`source_type` 和 distance threshold 篩選檢索結果。
