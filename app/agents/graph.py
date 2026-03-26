from typing import TypedDict, Optional

try:
    from langgraph.graph import END, StateGraph
except ImportError:
    from langgraph.graph.graph import END
    from langgraph.graph.state import StateGraph
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.documents import Document

from app.config import settings
from app.prompts.templates import RAG_PROMPT, DIRECT_PROMPT, build_history_messages, build_history_text
from app.rag.retriever import retrieve


# ── State 정의 ──────────────────────────────────────────────────────────────
class AgentState(TypedDict):
    query: str
    route: str                              # "rag" | "direct"
    documents: list[Document]
    context: str
    answer: str
    is_grounded: bool
    collection_name: str
    session_id: Optional[str]
    history: list[dict]                     # [{"role": "user"|"assistant", "content": "..."}]


# ── LLM ─────────────────────────────────────────────────────────────────────
def get_llm() -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.google_api_key,
        temperature=0,
        convert_system_message_to_human=True,  # Gemini는 system role 미지원 → human으로 변환
    )


# ── Nodes ────────────────────────────────────────────────────────────────────

RAG_HINTS = (
    "문서", "파일", "pdf", "자료", "근거", "출처", "리드미", "readme",
    "코드", "repo", "repository", "프로젝트", "이 저장소", "이 레포", "업로드",
)


def needs_rag(query: str, history: list[dict]) -> bool:
    """문서/프로젝트 맥락이 명확할 때만 RAG를 사용한다."""
    haystack = f"{build_history_text(history).lower()}\n{query.lower()}"
    return any(hint in haystack for hint in RAG_HINTS)

def router_node(state: AgentState) -> AgentState:
    """LLM 라우팅 대신 규칙 기반 라우팅으로 호출 수를 줄인다."""
    route = "rag" if needs_rag(state["query"], state.get("history", [])) else "direct"
    return {**state, "route": route}


def retriever_node(state: AgentState) -> AgentState:
    """ChromaDB에서 관련 문서 검색"""
    try:
        docs = retrieve(state["query"], state.get("collection_name", "default"))
    except Exception:
        docs = []
    context = "\n\n".join(
        f"[Source: {doc.metadata.get('source', 'unknown')}, "
        f"Page: {doc.metadata.get('page', '-')}]\n{doc.page_content}"
        for doc in docs
    )
    route = "rag" if docs else "direct"
    return {**state, "documents": docs, "context": context, "route": route}


def generator_node(state: AgentState) -> AgentState:
    """문서가 있으면 RAG, 없으면 direct로 자동 fallback."""
    llm = get_llm()
    history = build_history_messages(state.get("history", []))
    if state.get("route") == "rag" and state.get("context"):
        chain = RAG_PROMPT | llm
        result = chain.invoke({
            "query": state["query"],
            "context": state["context"],
            "history": history,
        })
        return {**state, "answer": result.content}

    chain = DIRECT_PROMPT | llm
    result = chain.invoke({
        "query": state["query"],
        "history": history,
    })
    return {**state, "answer": result.content, "documents": [], "context": "", "route": "direct"}


def direct_node(state: AgentState) -> AgentState:
    """히스토리 포함 직접 답변"""
    llm = get_llm()
    chain = DIRECT_PROMPT | llm
    result = chain.invoke({
        "query": state["query"],
        "history": build_history_messages(state.get("history", [])),
    })
    return {**state, "answer": result.content, "documents": [], "context": ""}


def validator_node(state: AgentState) -> AgentState:
    """추가 LLM 호출 없이 grounded 여부만 표시."""
    is_grounded = bool(state.get("context")) or state.get("route") == "direct"
    return {**state, "is_grounded": is_grounded}


# ── Conditional Edge ──────────────────────────────────────────────────────────

def should_retrieve(state: AgentState) -> str:
    return state["route"]  # "rag" → retriever_node, "direct" → direct_node


# ── Graph 조립 ───────────────────────────────────────────────────────────────

def build_graph() -> StateGraph:
    graph = StateGraph(AgentState)

    graph.add_node("router", router_node)
    graph.add_node("retriever", retriever_node)
    graph.add_node("generator", generator_node)
    graph.add_node("direct", direct_node)
    graph.add_node("validator", validator_node)

    graph.set_entry_point("router")

    graph.add_conditional_edges(
        "router",
        should_retrieve,
        {"rag": "retriever", "direct": "direct"},
    )

    graph.add_edge("retriever", "generator")
    graph.add_edge("generator", "validator")
    graph.add_edge("direct", "validator")
    graph.add_edge("validator", END)

    return graph.compile()


# 싱글턴 그래프 인스턴스
rag_graph = build_graph()
