import os
import tempfile
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from app.schemas.chat import IngestResponse
from app.rag.retriever import ingest_documents

router = APIRouter(prefix="/documents", tags=["Documents"])

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB


@router.post(
    "/ingest",
    response_model=IngestResponse,
    summary="Ingest document into vector store",
    description="PDF, TXT, MD 파일을 업로드하면 청크로 분할 후 ChromaDB에 저장합니다.",
)
async def ingest_document(
    file: UploadFile = File(..., description="PDF, TXT, or MD file"),
    collection_name: str = Form(default="default", description="ChromaDB collection name"),
) -> IngestResponse:
    # 확장자 검사
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {ALLOWED_EXTENSIONS}",
        )

    content = await file.read()

    # 파일 크기 검사
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File too large. Max size: 10MB")

    # 임시 파일에 저장 후 처리
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        tmp.write(content)
        tmp_path = tmp.name

    try:
        chunks_added = ingest_documents(tmp_path, collection_name)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingest error: {str(e)}")
    finally:
        os.unlink(tmp_path)

    return IngestResponse(
        message=f"Successfully ingested '{file.filename}'",
        chunks_added=chunks_added,
        collection_name=collection_name,
    )
