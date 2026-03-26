from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import HumanMessage, AIMessage, BaseMessage


# ── 히스토리 → LangChain 메시지 변환 ──────────────────────────────────────
def build_history_messages(history: list[dict]) -> list[BaseMessage]:
    """
    Redis에서 꺼낸 {"role": "user"|"assistant", "content": "..."} 리스트를
    LangChain BaseMessage 리스트로 변환.
    """
    messages: list[BaseMessage] = []
    for msg in history:
        if msg["role"] == "user":
            messages.append(HumanMessage(content=msg["content"]))
        elif msg["role"] == "assistant":
            messages.append(AIMessage(content=msg["content"]))
    return messages


def build_history_text(history: list[dict], max_turns: int = 5) -> str:
    """
    히스토리를 텍스트 블록으로 변환 (Router / Validator 등 단순 프롬프트용).
    최근 max_turns 턴만 포함해 토큰 낭비 방지.
    """
    if not history:
        return ""
    recent = history[-(max_turns * 2):]  # user+assistant 쌍이므로 *2
    lines = []
    for msg in recent:
        prefix = "User" if msg["role"] == "user" else "Assistant"
        lines.append(f"{prefix}: {msg['content']}")
    return "\n".join(lines)


# ── Router: RAG가 필요한지 판단 ─────────────────────────────────────────────
ROUTER_PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
        """You are a query router. Decide whether the user's question requires 
searching a knowledge base (RAG) or can be answered directly.

Respond with ONLY one word:
- "rag"    → question likely needs specific documents or context
- "direct" → general question answerable without documents

Be conservative: when in doubt, choose "rag".

{history_text}""",
    ),
    ("human", "{query}"),
])

# ── Generator: 검색된 문서 + 히스토리로 답변 생성 ──────────────────────────
RAG_PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
        """You are a helpful assistant. Answer the user's question based ONLY 
on the provided context. If the context does not contain enough information, 
say so clearly. Do not make up information.

Context:
{context}""",
    ),
    # 히스토리 메시지가 동적으로 삽입되는 placeholder
    ("placeholder", "{history}"),
    ("human", "{query}"),
])

# ── Direct: 히스토리 포함 직접 답변 ────────────────────────────────────────
DIRECT_PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
        "You are a helpful assistant. Answer the user's question concisely and accurately.",
    ),
    ("placeholder", "{history}"),
    ("human", "{query}"),
])

# ── Validator: 답변이 문서에 근거하는지 확인 ───────────────────────────────
VALIDATOR_PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
        """You are a fact-checker. Verify whether the answer is grounded in the context.
Respond with ONLY "grounded" or "not_grounded".""",
    ),
    ("human", "Context:\n{context}\n\nAnswer:\n{answer}"),
])
