from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    google_api_key: str
    gemini_model: str = "gemini-2.5-flash-lite"          # 무료 1,000 RPD
    gemini_embed_model: str = "models/gemini-embedding-001"
    chroma_persist_dir: str = "./chroma_db"
    chunk_size: int = 500
    chunk_overlap: int = 50
    retriever_top_k: int = 4
    redis_url: str = "redis://localhost:6379"

    class Config:
        env_file = ".env"

    @field_validator("gemini_embed_model")
    @classmethod
    def normalize_embed_model(cls, value: str) -> str:
        value = value.strip()
        if not value.startswith("models/"):
            return f"models/{value}"
        return value


settings = Settings()
