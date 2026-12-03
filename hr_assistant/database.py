
import chromadb
from .config import Config
from .custom_embedding import CustomEmbeddingFunction


class Database:

    def __init__(self):
        self.embedding_function = CustomEmbeddingFunction()

        self.client = chromadb.PersistentClient(
            path=Config.PERSISTENT_DIR
        )

        self.collection = self.client.get_or_create_collection(
            name=Config.COLLECTION_NAME,
            embedding_function=self.embedding_function
        )

    def delete_collection(self):
        self.client.delete_collection(Config.COLLECTION_NAME)

        self.collection = self.client.get_or_create_collection(
            name=Config.COLLECTION_NAME,
            embedding_function=self.embedding_function
        )

    def add_documents(self, documents, metadatas, ids):
        if not documents:
            return

        self.collection.add(
            documents=documents,
            metadatas=metadatas,
            ids=ids
        )

    def query(self, query_text, n_results=1):
        return self.collection.query(
            query_texts=[query_text],
            n_results=n_results
        )

    def get_tracked_files(self):
        result = self.collection.get(include=["metadatas"])

        tracked_files = {}

        for metadata in result["metadatas"]:
            source = metadata.get("source")

            if source and source not in tracked_files:
                tracked_files[source] = {
                    "hash": metadata.get("hash"),
                    "last_modified": metadata.get("last_modified"),
                    "source": source
                }

        return tracked_files

    def remove_document_by_source(self, source):
        self.collection.delete(
            where={"source": source}
        )

    def get_stats(self):
        result = self.collection.get(include=["metadatas"])

        files = {
            metadata["source"]
            for metadata in result["metadatas"]
            if metadata.get("source")
        }

        return f"""
        Nome Collezione: {self.collection.name}
        Numero totale Frammenti: {self.collection.count()}
        Numero Files Elaborati: {len(files)}
        """
