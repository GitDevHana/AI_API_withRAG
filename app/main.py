from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from app.api.routes import chat, documents
from app.memory.session import SessionManager


@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup: Redis 클라이언트는 첫 요청 시 자동 생성 (lazy init)
    yield
    # shutdown: Redis 연결 명시적 종료
    await SessionManager.close()


app = FastAPI(
    title="Multi-Agent RAG Chatbot",
    lifespan=lifespan,
    description="""
## 🤖 LangGraph 기반 멀티 에이전트 RAG 챗봇 API

### 에이전트 구조

```
User Query
    │
    ▼
┌─────────┐
│  Router │ ──── "direct" ────────────────────────┐
└─────────┘                                        │
    │ "rag"                                         │
    ▼                                               ▼
┌───────────┐    ┌───────────┐    ┌──────────┐  ┌────────┐
│ Retriever │ → │ Generator │ → │ Validator │← │ Direct │
└───────────┘    └───────────┘    └──────────┘  └────────┘
   ChromaDB         GPT-4o-mini      Grounding
   MMR Search       + History        Check
```

### 주요 기능
- **문서 업로드**: PDF/TXT/MD → 자동 청크 분할 → ChromaDB 저장
- **멀티턴 챗봇**: Redis 히스토리 기반 대화 문맥 유지 (TTL: 24h)
- **RAG**: 질문 의도 라우팅 → 문서 검색 → 답변 생성 → 근거 검증
""",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router, prefix="/api/v1")
app.include_router(documents.router, prefix="/api/v1")


@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse(url="/docs")


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "ok"}
