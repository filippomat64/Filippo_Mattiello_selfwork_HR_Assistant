import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    DOCUMENTS_DIR = "resumes"
    PERSISTENT_DIR = "data/chromadb"

    # Provider embeddings: "local" oppure "openai"
    EMBEDDING_PROVIDER = os.getenv(
        "EMBEDDING_PROVIDER", "local"
    ).lower()

    # Embeddings locali con Sentence Transformers
    MODEL_NAME = "all-mpnet-base-v2"
    MODEL_PATH = "modelli/mio_modello"

    # Embeddings commerciali con OpenAI
    OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

    # Selezione della collezione ChromaDB
    if EMBEDDING_PROVIDER == "local":
        COLLECTION_NAME = "CVs_semantic"
    elif EMBEDDING_PROVIDER == "openai":
        COLLECTION_NAME = "CVs_openai_text_embedding_3_small"
    else:
        raise ValueError("Provider embeddings non supportato")

    # Generazione delle risposte con Ollama
    LLM_MODEL = "llama3.2:3b"
    AI_API_URL = "http://localhost:11434/v1"
    AI_API_KEY = "ollama"