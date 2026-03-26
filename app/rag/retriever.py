from pathlib import Path
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from app.rag.vectorstore import get_vectorstore
from app.config import settings


def load_and_split(file_path: str) -> list[Document]:
    """파일을 로드하고 청크로 분할"""
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        loader = PyPDFLoader(file_path)
    elif suffix in (".txt", ".md"):
        loader = TextLoader(file_path, encoding="utf-8")
    else:
        raise ValueError(f"Unsupported file type: {suffix}")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        separators=["\n\n", "\n", ".", " "],
    )
    docs = loader.load()
    return splitter.split_documents(docs)


def ingest_documents(file_path: str, collection_name: str = "default") -> int:
    """문서를 ChromaDB에 저장, 추가된 청크 수 반환"""
    chunks = load_and_split(file_path)
    vectorstore = get_vectorstore(collection_name)
    vectorstore.add_documents(chunks)
    return len(chunks)


def retrieve(query: str, collection_name: str = "default") -> list[Document]:
    """쿼리와 관련된 문서 검색"""
    vectorstore = get_vectorstore(collection_name)
    retriever = vectorstore.as_retriever(
        search_type="mmr",  # Maximal Marginal Relevance - 다양성 확보
        search_kwargs={"k": settings.retriever_top_k, "fetch_k": 10},
    )
    return retriever.invoke(query)
