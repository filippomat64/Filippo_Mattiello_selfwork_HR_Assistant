import os
from chromadb.api.types import EmbeddingFunction
from .config import Config


class CustomEmbeddingFunction(EmbeddingFunction):

    def __init__(self):
        self.provider = Config.EMBEDDING_PROVIDER

        if self.provider == "local":

            from sentence_transformers import SentenceTransformer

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

                self.embedding_function.save(self.model_path)

                print("Modello salvato localmente!")

        elif self.provider == "openai":

            from openai import OpenAI

            if not Config.OPENAI_API_KEY:
                raise ValueError(
                    "OPENAI_API_KEY non presente nel file .env"
                )

            self.model_name = Config.OPENAI_EMBEDDING_MODEL

            self.client = OpenAI(
                api_key=Config.OPENAI_API_KEY,
                base_url="https://api.openai.com/v1"
            )

            print(f"Modello OpenAI selezionato: {self.model_name}")

        else:
            raise ValueError("Provider embeddings non supportato")

    def __call__(self, input):

        if not input:
            return []

        if self.provider == "local":

            embeddings = self.embedding_function.encode(input)

            return embeddings.tolist()

        elif self.provider == "openai":

            response = self.client.embeddings.create(
                model=self.model_name,
                input=input
            )

            return [
                item.embedding for item in response.data
            ]