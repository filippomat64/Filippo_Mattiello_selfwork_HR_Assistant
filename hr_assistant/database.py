
# database.py
import chromadb
from chromadb.utils import embedding_functions
from .config import Config


class Database:
    def __init__(self):
        self.openai_ef = embedding_functions.OpenAIEmbeddingFunction(
            api_key=Config.OPENAI_KEY, model_name=Config.MODEL_NAME
        )

        # Initialize persistent client
        self.client = chromadb.PersistentClient(path=Config.PERSISTENT_DIR)
        self.collection = self.client.get_or_create_collection(
            name=Config.COLLECTION_NAME, embedding_function=self.openai_ef
        )

    def add_documents(self, documents, metadatas, ids):

        # Recuperiamo i metadati dei documenti già presenti nel database
        existing_data = self.collection.get(include=["metadatas"])

        existing_files = {}

        for metadata in existing_data["metadatas"]:
            source = metadata.get("source")
            file_hash = metadata.get("file_hash")

            if source:
                existing_files[source] = file_hash

        # Creiamo un elenco dei curriculum presenti nella cartella
        incoming_files = {}

        for metadata in metadatas:
            incoming_files[metadata["source"]] = metadata["file_hash"]

        # Eliminiamo i curriculum che non esistono più nella cartella
        for source in existing_files:
            if source not in incoming_files:
                self.collection.delete(where={"source": source})

        # Controlliamo i curriculum nuovi e quelli modificati
        for source, file_hash in incoming_files.items():

            # Se il curriculum è già presente e non è cambiato, lo saltiamo
            if source in existing_files and existing_files[source] == file_hash:
                continue

            # Se è già presente ma è cambiato, eliminiamo la vecchia versione
            if source in existing_files:
                self.collection.delete(where={"source": source})

            # Recuperiamo tutti i chunk appartenenti a questo curriculum
            indexes = [
                i for i, metadata in enumerate(metadatas)
                if metadata["source"] == source
            ]

            # Inseriamo i chunk aggiornati nel database
            self.collection.add(
                documents=[documents[i] for i in indexes],
                metadatas=[metadatas[i] for i in indexes],
                ids=[ids[i] for i in indexes]
            )

    def query(self, query_text, n_results=1):
        return self.collection.query(query_texts=[query_text], n_results=n_results)

    def get_stats(self):
        result = self.collection.get(include=["metadatas"])

        # Recuperiamo i nomi dei curriculum senza duplicati
        files = set()

        for metadata in result["metadatas"]:
            source = metadata.get("source")

            if source:
                files.add(source)

        return f"""
        Nome Collezione: {self.collection.name}
        Numero totale Frammenti: {self.collection.count()}
        Numero Files Elaborati: {len(files)}
        """
