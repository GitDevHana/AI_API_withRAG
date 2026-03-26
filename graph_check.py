from typing import TypedDict, Optional
from langgraph.graph import StateGraph, END
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.documents import Document

from app.config import settings
from app.prompts.templates import (
    ROUTER_PROMPT, RAG_PROMPT, DIRECT_PROMPT, VALIDATOR_PROMPT,
    build_history_messages, build_history_text,
)
from app.rag.retriever import retrieve


# ?€?€ State ?•ì˜ ?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€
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


# ?€?€ LLM ?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€
def get_llm() -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.google_api_key,
        temperature=0,
        convert_system_message_to_human=True,  # Gemini??system role ë¯¸ì?????human?¼ë¡œ ë³€??    )


# ?€?€ Nodes ?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€

def router_node(state: AgentState) -> AgentState:
    """RAGê°€ ?„ìš”?œì? ?ë‹¨ (?ˆìŠ¤? ë¦¬ ì»¨í…?¤íŠ¸ ?¬í•¨)"""
    llm = get_llm()
    chain = ROUTER_PROMPT | llm
    result = chain.invoke({
        "query": state["query"],
        "history_text": build_history_text(state.get("history", [])),
    })
    route = result.content.strip().lower()
    if route not in ("rag", "direct"):
        route = "rag"
    return {**state, "route": route}


def retriever_node(state: AgentState) -> AgentState:
    """ChromaDB?ì„œ ê´€??ë¬¸ì„œ ê²€??""
    docs = retrieve(state["query"], state.get("collection_name", "default"))
    context = "\n\n".join(
        f"[Source: {doc.metadata.get('source', 'unknown')}, "
        f"Page: {doc.metadata.get('page', '-')}]\n{doc.page_content}"
        for doc in docs
    )
    return {**state, "documents": docs, "context": context}


def generator_node(state: AgentState) -> AgentState:
    """ë¬¸ì„œ ì»¨í…?¤íŠ¸ + ?€???ˆìŠ¤? ë¦¬ë¡??µë? ?ì„±"""
    llm = get_llm()
    chain = RAG_PROMPT | llm
    result = chain.invoke({
        "query": state["query"],
        "context": state["context"],
        # placeholder??LangChain ë©”ì‹œì§€ ë¦¬ìŠ¤??ì£¼ìž…
        "history": build_history_messages(state.get("history", [])),
    })
    return {**state, "answer": result.content}


def direct_node(state: AgentState) -> AgentState:
    """?ˆìŠ¤? ë¦¬ ?¬í•¨ ì§ì ‘ ?µë?"""
    llm = get_llm()
    chain = DIRECT_PROMPT | llm
    result = chain.invoke({
        "query": state["query"],
        "history": build_history_messages(state.get("history", [])),
    })
    return {**state, "answer": result.content, "documents": [], "context": ""}


def validator_node(state: AgentState) -> AgentState:
    """?µë???ë¬¸ì„œ??ê·¼ê±°?˜ëŠ”ì§€ ê²€ì¦?""
    if not state.get("context"):
        return {**state, "is_grounded": True}

    llm = get_llm()
    chain = VALIDATOR_PROMPT | llm
    result = chain.invoke({"context": state["context"], "answer": state["answer"]})
    is_grounded = "grounded" in result.content.strip().lower()
    return {**state, "is_grounded": is_grounded}


# ?€?€ Conditional Edge ?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€

def should_retrieve(state: AgentState) -> str:
    return state["route"]  # "rag" ??retriever_node, "direct" ??direct_node


# ?€?€ Graph ì¡°ë¦½ ?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€?€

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


# ?±ê???ê·¸ëž˜???¸ìŠ¤?´ìŠ¤
rag_graph = build_graph()
