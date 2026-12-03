
import os


class Config:
    DOCUMENTS_DIR = "resumes"
    COLLECTION_NAME = "CVs_semantic"
    PERSISTENT_DIR = "data/chromadb"

    # Embeddings con Sentence Transformers
    EMBEDDING_PROVIDER = "local"
    MODEL_NAME = "all-mpnet-base-v2"
    MODEL_PATH = "modelli/mio_modello"

    # Generazione delle risposte con Ollama
    LLM_MODEL = "llama3.2:3b"
    AI_API_URL = "http://localhost:11434/v1"
    AI_API_KEY = "ollama"
