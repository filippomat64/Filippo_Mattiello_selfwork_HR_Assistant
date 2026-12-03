
import os
from chromadb.api.types import EmbeddingFunction
from sentence_transformers import SentenceTransformer
from .config import Config


class CustomEmbeddingFunction(EmbeddingFunction):

    def __init__(self):
        self.model_name = Config.MODEL_NAME
        self.model_path = Config.MODEL_PATH

        if os.path.exists(self.model_path):
            print("Caricamento modello locale...")
            self.embedding_function = SentenceTransformer(
                self.model_path
            )
        else:
            print("Download del modello Sentence Transformers...")

            self.embedding_function = SentenceTransformer(
                self.model_name
            )

            os.makedirs(
                os.path.dirname(self.model_path),
                exist_ok=True
            )

            self.embedding_function.save(
                self.model_path
            )

            print("Modello salvato localmente!")

    def __call__(self, input):
        embeddings = self.embedding_function.encode(input)
        return embeddings.tolist()
