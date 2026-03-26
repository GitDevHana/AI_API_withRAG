# 🤖 Multi-Agent RAG Chatbot

LangGraph 기반 멀티 에이전트 RAG(Retrieval-Augmented Generation) 챗봇 API 서버.  
문서를 업로드하면 자동으로 벡터 DB에 저장하고, 질문 의도에 따라 에이전트가 동적으로 라우팅하여 답변을 생성합니다.

---

## 📐 Architecture

```
User Query
    │
    ▼
┌─────────┐
│  Router │ ──── "direct" ────────────────────────┐
└─────────┘                                        │
    │ "rag"                                         │
    ▼                                               ▼
┌───────────┐   ┌───────────┐   ┌───────────┐  ┌────────┐
│ Retriever │ → │ Generator │ → │ Validator │← │ Direct │
└───────────┘   └───────────┘   └───────────┘  └────────┘
   ChromaDB        GPT-4o-mini    Grounding
   MMR Search      + History      Check
```

| 노드 | 역할 |
|------|------|
| **Router** | 질문이 문서 검색이 필요한지 LLM이 판단 (`rag` / `direct`) |
| **Retriever** | ChromaDB에서 MMR 방식으로 관련 문서 검색 |
| **Generator** | 검색된 컨텍스트 + 대화 히스토리 기반 답변 생성 |
| **Direct** | 일반 지식 질문은 검색 없이 히스토리만 참조하여 직접 답변 |
| **Validator** | 생성된 답변이 문서에 근거하는지 검증 |

---

## 🛠 Tech Stack

| 분류 | 기술 |
|------|------|
| API 서버 | FastAPI + Uvicorn |
| 에이전트 오케스트레이션 | LangGraph |
| LLM / 임베딩 | LangChain + Google Gemini 2.5 Flash-Lite (무료 1,000 RPD) |
| 벡터 DB | ChromaDB (MMR 검색, 로컬 영속화) |
| 세션 메모리 | Redis (멀티턴 히스토리, TTL 24h) |
| 컨테이너 | Docker (multi-stage build, 비루트 유저) |

---

## 🚀 Quick Start (PowerShell)

### 사전 요구사항

- Python 3.11+
- Docker Desktop
- Google API Key (무료)

### 1. 프로젝트 준비

```powershell
# 압축 해제 후 디렉토리 이동
Expand-Archive -Path rag-agent-chatbot.zip -DestinationPath .
cd rag-agent-chatbot

# .env 파일 생성
Copy-Item .env.example .env

# API 키 입력 (메모장으로 열기)
notepad .env
```

### 0. Google API Key 무료 발급 (최초 1회)

1. [aistudio.google.com/apikey](https://aistudio.google.com/apikey) 접속
2. **Create API key** 클릭
3. `AIza`로 시작하는 키 복사

`.env` 파일에서 아래 항목을 본인 키로 교체합니다.

```env
GOOGLE_API_KEY=AIza...   # ← aistudio.google.com/apikey 에서 무료 발급
```

---

### 2-A. 로컬 실행 (venv)

```powershell
# 가상환경 생성 및 활성화
python -m venv venv
.\venv\Scripts\Activate.ps1

# 패키지 설치
pip install -r requirements.txt

# Redis 컨테이너 실행 (Docker Desktop 필요)
docker run -d --name redis -p 6379:6379 redis:7-alpine

# 서버 실행
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

> ⚠️ 실행 정책 오류 발생 시 아래 명령 후 재시도
> ```powershell
> Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
> ```

---

### 2-B. Docker 실행

```powershell
# 이미지 빌드
docker build -t rag-chatbot .

# Redis 컨테이너 실행
docker run -d --name redis -p 6379:6379 redis:7-alpine

# 앱 컨테이너 실행
# - chroma_db 볼륨 마운트로 벡터 데이터 영속화
# - --link redis 로 컨테이너 간 내부 네트워크 연결
docker run -d --name rag-chatbot `
  -p 8000:8000 `
  --env-file .env `
  -e REDIS_URL=redis://redis:6379 `
  -v "${PWD}/chroma_db:/app/chroma_db" `
  --link redis `
  rag-chatbot
```

> 💡 PowerShell 줄 이음은 백틱(`` ` ``)을 사용합니다 (bash의 `\` 대신)

```powershell
# 실행 확인
docker ps
docker logs rag-chatbot
```

---

### 3. Swagger UI 접속

```
http://localhost:8000/docs
```

---

## 📡 API 사용법 (PowerShell)

### ✅ 헬스 체크

```powershell
Invoke-RestMethod -Uri "http://localhost:8000/health"
```

**응답**
```json
{ "status": "ok" }
```

---

### 📄 문서 업로드

PDF, TXT, MD 파일을 업로드하면 자동으로 청크 분할 후 ChromaDB에 저장됩니다.

```powershell
$filePath = "C:\Users\yourname\Documents\sample.pdf"

$form = @{
    file            = Get-Item -Path $filePath
    collection_name = "default"
}

Invoke-RestMethod `
    -Uri    "http://localhost:8000/api/v1/documents/ingest" `
    -Method Post `
    -Form   $form
```

**응답**
```json
{
  "message": "Successfully ingested 'sample.pdf'",
  "chunks_added": 42,
  "collection_name": "default"
}
```

---

### 💬 챗봇 질문 (1번째 턴)

```powershell
$body = @{
    query      = "문서에서 설명하는 주요 내용은 무엇인가요?"
    session_id = "user-001"
} | ConvertTo-Json -Depth 3

Invoke-RestMethod `
    -Uri         "http://localhost:8000/api/v1/chat" `
    -Method      Post `
    -Body        $body `
    -ContentType "application/json"
```

**응답**
```json
{
  "answer": "문서에 따르면 ...",
  "sources": [
    {
      "content": "관련 문서 내용 일부 (최대 300자)...",
      "source": "sample.pdf",
      "page": 3
    }
  ],
  "route": "rag",
  "session_id": "user-001"
}
```

> `route` 필드로 에이전트가 선택한 경로를 확인할 수 있습니다.
> - `"rag"` → 문서를 검색해서 답변
> - `"direct"` → 문서 없이 직접 답변

---

### 💬 챗봇 질문 (2번째 턴 — 문맥 유지)

같은 `session_id`를 사용하면 Redis에 저장된 이전 대화를 참조합니다.

```powershell
$body = @{
    query      = "방금 설명한 내용의 핵심 장점은 뭔가요?"
    session_id = "user-001"
} | ConvertTo-Json -Depth 3

Invoke-RestMethod `
    -Uri         "http://localhost:8000/api/v1/chat" `
    -Method      Post `
    -Body        $body `
    -ContentType "application/json"
```

---

### 🕒 대화 히스토리 조회

```powershell
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/chat/user-001/history"
```

**응답**
```json
{
  "session_id": "user-001",
  "message_count": 4,
  "ttl_seconds": 85312,
  "history": [
    { "role": "user",      "content": "문서에서 설명하는 주요 내용은..." },
    { "role": "assistant", "content": "문서에 따르면 ..." },
    { "role": "user",      "content": "방금 설명한 내용의 핵심 장점은..." },
    { "role": "assistant", "content": "주요 장점으로는 ..." }
  ]
}
```

---

### 🗑️ 세션 삭제

```powershell
Invoke-RestMethod `
    -Uri    "http://localhost:8000/api/v1/chat/user-001" `
    -Method Delete
```

---

## 🐳 Docker 관리 명령어

```powershell
# 컨테이너 상태 확인
docker ps -a

# 앱 로그 실시간 확인
docker logs -f rag-chatbot

# 컨테이너 중지 / 시작
docker stop rag-chatbot redis
docker start redis
docker start rag-chatbot

# 컨테이너 + 이미지 전체 삭제 (초기화)
docker stop rag-chatbot redis
docker rm rag-chatbot redis
docker rmi rag-chatbot

# chroma_db 데이터 초기화 (벡터 DB 리셋)
Remove-Item -Recurse -Force .\chroma_db
```

---

## 🗂 Project Structure

```
rag-agent-chatbot/
├── app/
│   ├── main.py                # FastAPI 앱 진입점, lifespan 이벤트
│   ├── config.py              # 환경변수 관리 (pydantic-settings)
│   ├── agents/
│   │   └── graph.py           # LangGraph StateGraph 워크플로우 정의
│   ├── memory/
│   │   └── session.py         # Redis 멀티턴 히스토리 (load / save / TTL)
│   ├── rag/
│   │   ├── vectorstore.py     # ChromaDB 싱글턴 팩토리
│   │   └── retriever.py       # 문서 로딩 · 청킹 · MMR 검색
│   ├── prompts/
│   │   └── templates.py       # 프롬프트 템플릿 + 히스토리 포맷터
│   ├── schemas/
│   │   └── chat.py            # Pydantic 요청 / 응답 모델
│   └── api/routes/
│       ├── chat.py            # POST /chat · GET /chat/{id}/history · DELETE /chat/{id}
│       └── documents.py       # POST /documents/ingest
├── Dockerfile                 # Multi-stage build (builder + runtime)
├── requirements.txt
├── .env.example
└── .gitignore
```

---

## ⚙️ 환경변수

| 변수 | 설명 | 기본값 |
|------|------|--------|
| `GOOGLE_API_KEY` | Google AI Studio API 키 ([무료 발급](https://aistudio.google.com/apikey)) | **필수** |
| `GEMINI_MODEL` | 사용할 Gemini 모델 | `gemini-2.5-flash-lite` |
| `GEMINI_EMBED_MODEL` | 임베딩 모델 | `models/text-embedding-004` |
| `CHROMA_PERSIST_DIR` | ChromaDB 로컬 저장 경로 | `./chroma_db` |
| `CHUNK_SIZE` | 텍스트 청크 최대 크기 (토큰) | `500` |
| `CHUNK_OVERLAP` | 청크 간 오버랩 크기 | `50` |
| `RETRIEVER_TOP_K` | MMR 최종 반환 문서 수 | `4` |
| `REDIS_URL` | Redis 연결 URL | `redis://localhost:6379` |

### 💡 Gemini 무료 한도 (2026년 3월 기준)

| 모델 | RPM | RPD(일일) | 비고 |
|------|-----|-----------|------|
| `gemini-2.5-flash-lite` | 15 | **1,000** | ✅ 기본값 — 쌀먹용 |
| `gemini-2.5-flash` | 10 | 500 | 품질 우선 시 선택 |
| `gemini-2.5-pro` | 5 | 100 | 복잡한 추론 필요 시 |

> RPD 초과 시 자정(태평양 시간, 한국 기준 오후 5시)에 리셋됩니다.

---

## ❓ 트러블슈팅

**`Activate.ps1` 실행 오류**
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

**Docker 볼륨 마운트 경로 오류 (Windows 절대경로)**
```powershell
docker run -v "C:/Users/yourname/rag-agent-chatbot/chroma_db:/app/chroma_db" ...
```

**포트 충돌 (8000 / 6379)**
```powershell
# 사용 중인 PID 확인
netstat -ano | findstr :8000
netstat -ano | findstr :6379

# 해당 프로세스 종료
Stop-Process -Id <PID> -Force
```

**Redis 연결 실패**
```powershell
docker ps | findstr redis   # 컨테이너 실행 여부 확인
docker logs redis           # 에러 로그 확인
```
