import uuid
from fastapi import APIRouter, HTTPException
from app.schemas.chat import ChatRequest, ChatResponse, SourceDocument
from app.agents.graph import rag_graph
from app.memory.session import SessionManager

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post(
    "",
    response_model=ChatResponse,
    summary="Chat with RAG Agent",
    description="""
멀티 에이전트 RAG 챗봇 엔드포인트.

**에이전트 흐름:**
1. **History Load** - Redis에서 session_id로 기존 대화 히스토리 로드
2. **Router** - 질문 + 히스토리 기반으로 `rag` / `direct` 판단
3. **Retriever** *(rag only)* - ChromaDB에서 관련 문서 MMR 검색
4. **Generator** *(rag only)* - 문서 + 히스토리 포함 답변 생성
5. **Direct** *(direct only)* - 히스토리 포함 직접 답변
6. **Validator** - 답변의 문서 근거 여부 검증
7. **History Save** - 이번 턴(user+assistant)을 Redis에 저장
""",
)
async def chat(request: ChatRequest) -> ChatResponse:
    session_id = request.session_id or str(uuid.uuid4())

    # ── 1. 기존 히스토리 로드 ─────────────────────────────────────────────
    history = await SessionManager.load_history(session_id)

    initial_state = {
        "query": request.query,
        "route": "",
        "documents": [],
        "context": "",
        "answer": "",
        "is_grounded": False,
        "collection_name": "default",
        "session_id": session_id,
        "history": history,
    }

    # ── 2. 에이전트 실행 ──────────────────────────────────────────────────
    try:
        result = await rag_graph.ainvoke(initial_state)
    except Exception as e:
        message = str(e)
        lowered = message.lower()
        if "429" in message or "quota" in lowered or "rate limit" in lowered:
            raise HTTPException(status_code=429, detail=f"LLM rate limit exceeded: {message}")
        raise HTTPException(status_code=500, detail=f"Agent error: {message}")

    # ── 3. 이번 턴 히스토리 저장 ──────────────────────────────────────────
    await SessionManager.save_turn(
        session_id=session_id,
        user_message=request.query,
        assistant_message=result["answer"],
    )

    sources = [
        SourceDocument(
            content=doc.page_content[:300],
            source=doc.metadata.get("source", "unknown"),
            page=doc.metadata.get("page"),
        )
        for doc in result.get("documents", [])
    ]

    return ChatResponse(
        answer=result["answer"],
        sources=sources,
        route=result["route"],
        session_id=session_id,
    )


@router.delete(
    "/{session_id}",
    summary="Delete session history",
    description="특정 세션의 대화 히스토리를 Redis에서 삭제합니다.",
)
async def delete_session(session_id: str):
    await SessionManager.delete_session(session_id)
    return {"message": f"Session '{session_id}' deleted."}


@router.get(
    "/{session_id}/history",
    summary="Get session history",
    description="특정 세션의 전체 대화 히스토리와 남은 TTL을 반환합니다.",
)
async def get_history(session_id: str):
    history = await SessionManager.load_history(session_id)
    ttl = await SessionManager.get_ttl(session_id)
    return {
        "session_id": session_id,
        "message_count": len(history),
        "ttl_seconds": ttl,
        "history": history,
    }
