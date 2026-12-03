import os
import uuid
import hashlib
import mimetypes
import tempfile
import shutil
from zipfile import ZipFile
from markitdown import MarkItDown

from .config import Config
from .semantic_chunking import SemanticChunking


class DocumentProcessor:
    SUPPORTED_EXTENSIONS = {
        '.txt': 'text', '.pdf': 'document',
        '.doc': 'document', '.docx': 'document',
        '.ppt': 'presentation', '.pptx': 'presentation',
        '.xls': 'spreadsheet', '.xlsx': 'spreadsheet',
        '.html': 'web', '.htm': 'web', '.csv': 'data',
        '.json': 'data', '.xml': 'data', '.zip': 'archive',
    }

    @staticmethod
    def read_first_lines(file_path, n_lines=100):
        try:
            text = DocumentProcessor._read_content(file_path)
            return text.splitlines()[:n_lines]
        except Exception as error:
            print(f'Errore lettura {file_path}: {error}')
            return []

    @staticmethod
    def get_file_hash(file_path):
        hash_md5 = hashlib.md5()
        with open(file_path, 'rb') as file:
            for chunk in iter(lambda: file.read(4096), b''):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()

    @staticmethod
    def get_document_metadata(file_path):
        extension = os.path.splitext(file_path)[1].lower()
        return {
            'hash': DocumentProcessor.get_file_hash(file_path),
            'last_modified': os.path.getmtime(file_path),
            'source': os.path.basename(file_path),
            'file_type': DocumentProcessor.SUPPORTED_EXTENSIONS[extension],
            'mime_type': mimetypes.guess_type(file_path)[0] or 'application/octet-stream',
            'extension': extension,
        }

    @staticmethod
    def _convert_to_markdown(file_path):
        if file_path.lower().endswith('.txt'):
            with open(file_path, 'r', encoding='utf-8') as file:
                return file.read()
        return MarkItDown().convert_local(file_path).text_content

    @staticmethod
    def _process_zip_file(file_path):
        results = []
        with tempfile.TemporaryDirectory() as temp_dir:
            with ZipFile(file_path) as archive:
                for index, member in enumerate(archive.infolist()):
                    extension = os.path.splitext(member.filename)[1].lower()
                    if member.is_dir() or extension == '.zip':
                        continue
                    if extension not in DocumentProcessor.SUPPORTED_EXTENSIONS:
                        continue
                    # Usiamo nomi temporanei sicuri, senza estrarre i percorsi dello ZIP.
                    target = os.path.join(temp_dir, f'{index}{extension}')
                    with archive.open(member) as source, open(target, 'wb') as output:
                        shutil.copyfileobj(source, output)
                    content = DocumentProcessor._convert_to_markdown(target)
                    if content.strip():
                        results.append(f'File: {member.filename}\n{content}')
        return '\n\n'.join(results)

    @staticmethod
    def _read_content(file_path):
        if file_path.lower().endswith('.zip'):
            return DocumentProcessor._process_zip_file(file_path)
        return DocumentProcessor._convert_to_markdown(file_path)

    @staticmethod
    def process_single_document(file_path, embedding_function):
        content = DocumentProcessor._read_content(file_path)
        metadata = DocumentProcessor.get_document_metadata(file_path)
        semantic_chunking = SemanticChunking(
            breakpoint_percentile=65,
            buffer_size=3,
            embedding_function=embedding_function,
        )
        chunks = [chunk.strip() for chunk in semantic_chunking.chunk_text(content) if chunk.strip()]
        return chunks, [metadata.copy() for _ in chunks], [str(uuid.uuid4()) for _ in chunks]

    @staticmethod
    def process_documents(db):
        current_files = {
            filename: DocumentProcessor.get_document_metadata(os.path.join(Config.DOCUMENTS_DIR, filename))
            for filename in os.listdir(Config.DOCUMENTS_DIR)
            if os.path.splitext(filename)[1].lower() in DocumentProcessor.SUPPORTED_EXTENSIONS
            and os.path.isfile(os.path.join(Config.DOCUMENTS_DIR, filename))
        }
        existing_files = db.get_tracked_files()
        files_to_add = set(current_files) - set(existing_files)
        files_to_remove = set(existing_files) - set(current_files)
        files_to_update = {
            filename for filename in set(current_files) & set(existing_files)
            if current_files[filename]['hash'] != existing_files[filename]['hash']
        }
        added = updated = 0
        for action, files in [('add', files_to_add), ('update', files_to_update)]:
            for filename in files:
                file_path = os.path.join(Config.DOCUMENTS_DIR, filename)
                try:
                    documents, metadatas, ids = DocumentProcessor.process_single_document(file_path, db.embedding_function)
                except Exception as error:
                    print(f'Errore conversione {filename}: {error}')
                    continue
                if not documents:
                    print(f'Nessun testo trovato in {filename}')
                    continue
                if action == 'update':
                    db.remove_document_by_source(filename)
                db.add_documents(documents, metadatas, ids)
                if action == 'add':
                    added += 1
                else:
                    updated += 1

        for filename in files_to_remove:
            db.remove_document_by_source(filename)

        return added, updated, len(files_to_remove)
