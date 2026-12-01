
import os
import uuid
import hashlib
from .config import Config


# Scegliamo quale tecnica di chunking utilizzare
CHUNKING_METHOD = "headings"


class DocumentProcessor:

    @staticmethod
    def process_documents(db):
        documents = []
        metadatas = []
        ids = []

        # Recuperiamo i metadati dei curriculum già presenti nel database
        existing_data = db.collection.get(include=["metadatas"])

        existing_files = {}

        for metadata in existing_data["metadatas"]:
            source = metadata.get("source")
            file_hash = metadata.get("file_hash")

            if source:
                existing_files[source] = file_hash

        # Elenco dei curriculum presenti nella cartella
        incoming_files = {}

        for filename in os.listdir(Config.DOCUMENTS_DIR):
            if filename.endswith(".txt"):

                file_path = os.path.join(Config.DOCUMENTS_DIR, filename)

                with open(file_path, "r", encoding="utf-8") as file:
                    text = file.read()

                file_hash = hashlib.md5(
                    text.encode("utf-8")
                ).hexdigest()

                incoming_files[filename] = file_hash

                # Tecnica 1: divisione tramite titoli
                if CHUNKING_METHOD == "headings":
                    chunks = text.split("### ")

                # Tecnica 2: divisione tramite paragrafi
                elif CHUNKING_METHOD == "paragraphs":
                    chunks = text.split("\n\n")

                # Tecnica 3: divisione ogni 500 caratteri
                elif CHUNKING_METHOD == "fixed":
                    chunks = [
                        text[i:i + 500]
                        for i in range(0, len(text), 500)
                    ]

                else:
                    chunks = [text]

                for chunk in chunks:
                    if chunk.strip():
                        documents.append(chunk.strip())
                        metadatas.append({
                            "source": filename,
                            "file_hash": file_hash
                        })
                        ids.append(str(uuid.uuid4()))

        # Individuiamo i curriculum aggiunti, modificati ed eliminati
        added_files = set(incoming_files.keys()) - set(existing_files.keys())

        removed_files = set(existing_files.keys()) - set(incoming_files.keys())

        updated_files = {
            filename
            for filename in set(incoming_files.keys()) & set(existing_files.keys())
            if incoming_files[filename] != existing_files[filename]
        }

        # Eseguiamo la sincronizzazione usando il metodo già presente nel Database
        db.add_documents(documents, metadatas, ids)

        # Restituiamo il numero delle operazioni effettuate
        return (
            len(added_files),
            len(updated_files),
            len(removed_files)
        )

    @staticmethod
    def read_first_lines(file_path, n_lines=100):
        with open(file_path, "r", encoding="utf-8") as file:
            return [
                line.strip()
                for line, _ in zip(file, range(n_lines))
            ]
