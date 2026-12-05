import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "postgresql://localhost/smartrag",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MAX_CONTENT_LENGTH = int(
        os.environ.get("MAX_CONTENT_LENGTH", 10 * 1024 * 1024)
    )
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", "uploads")


    RAG_GENERATION_MODEL = os.environ.get(
        "RAG_GENERATION_MODEL", "qwen2.5:3b"
    )

    # Optional independent TXT model; PDF keeps RAG_GENERATION_MODEL.
    RAG_TXT_GENERATION_MODEL = os.environ.get("RAG_TXT_GENERATION_MODEL", "").strip()

    RAG_CITATION_MODEL = os.environ.get(
        "RAG_CITATION_MODEL", "qwen2.5:3b"
    )

    RAG_RELEVANCE_MODEL = os.environ.get(
        "RAG_RELEVANCE_MODEL", "qwen2.5:3b"
    )

    RAG_CITATION_THINK = os.environ.get(
        "RAG_CITATION_THINK", "default"
    ).strip().lower()

    RAG_RELEVANCE_THINK = os.environ.get(
        "RAG_RELEVANCE_THINK", "default"
    ).strip().lower()


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False


config = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
}