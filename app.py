import os
import shutil
import chainlit as cl

from hr_assistant.document_processor import DocumentProcessor
from hr_assistant.database import Database
from hr_assistant.config import Config
from hr_assistant.utils import LLMHelper

os.makedirs(Config.DOCUMENTS_DIR, exist_ok=True)
db = Database()
added, updated, removed = DocumentProcessor.process_documents(db)
print(f'Document sync complete: {added} added, {updated} updated, {removed} removed', flush=True)

SYSTEM_PROMPT = '''Sei un assistente specializzato nel mondo HR.
Individua il candidato più adatto alla richiesta usando soltanto il curriculum fornito.
Non inventare cognomi, recapiti o competenze. Indica i dati mancanti come non disponibili.
Un numero di telefono incompleto non è utilizzabile.'''


@cl.set_starters
async def set_starters():
    return [cl.Starter(label='Ricerca candidato',
                       message='Cercami un candidato con le competenze di un saldatore')]


@cl.action_callback('db_stats')
async def on_db_stats(action: cl.Action):
    await cl.Message(author='system_assistant', content=db.get_stats()).send()


@cl.action_callback('db_reindex')
async def on_db_reindex(action: cl.Action):
    added, updated, removed = DocumentProcessor.process_documents(db)
    await cl.Message(author='system_assistant', content=(f'Curriculum aggiunti: {added}\n'
                              f'Curriculum aggiornati: {updated}\n'
                              f'Curriculum eliminati: {removed}')).send()


@cl.action_callback('db_remove')
async def on_db_remove(action: cl.Action):
    db.delete_collection()
    await cl.Message(author='system_assistant', content='Database svuotato. I file originali sono conservati. Usa Reindex Database per indicizzarli nuovamente.').send()


@cl.on_chat_start
async def start():
    actions = [
        cl.Action(name='db_stats', icon='mouse-pointer-click', payload={'value': 'db_stats'}, label='Statistiche Database'),
        cl.Action(name='db_reindex', icon='mouse-pointer-click', payload={'value': 'db_reindex'}, label='Reindex Database'),
        cl.Action(name='db_remove', icon='mouse-pointer-click', payload={'value': 'db_remove'}, label='Svuota completamente il Database'),
    ]
    await cl.Message(author='system_assistant', content='Informazioni del sistema:', actions=actions).send()


async def upload_files(elements):
    saved = []
    for element in elements:
        name = os.path.basename(element.name or '')
        path = getattr(element, 'path', None)
        extension = os.path.splitext(name)[1].lower()
        if not path or extension not in DocumentProcessor.SUPPORTED_EXTENSIONS:
            await cl.Message(author='system_assistant', content=f'File non supportato: {name}').send()
            continue
        try:
            destination = os.path.join(Config.DOCUMENTS_DIR, name)
            if os.path.exists(destination):
                if DocumentProcessor.get_file_hash(path) != DocumentProcessor.get_file_hash(destination):
                    await cl.Message(author='system_assistant', content=f'File {name} già presente con contenuto diverso. Rinominalo prima di caricarlo.').send()
                    continue
            else:
                shutil.copyfile(path, destination)
            saved.append(name)
        except Exception as error:
            await cl.Message(author='system_assistant', content=f'Errore caricamento {name}: {error}').send()
    if saved:
        added, updated, removed = DocumentProcessor.process_documents(db)
        tracked = db.get_tracked_files()
        for name in dict.fromkeys(saved):
            if name in tracked and tracked[name]['hash'] == DocumentProcessor.get_file_hash(os.path.join(Config.DOCUMENTS_DIR, name)):
                await cl.Message(author='system_assistant', content=f'File {name} caricato e indicizzato.').send()
            else:
                await cl.Message(author='system_assistant', content=f'File {name} salvato ma non indicizzato. Controlla il terminale.').send()
        await cl.Message(author='system_assistant', content=f'Sincronizzazione: {added} aggiunti, {updated} aggiornati, {removed} eliminati.').send()


@cl.on_message
async def handle_message(message: cl.Message):
    try:
        if message.elements:
            await cl.Message(author='system_assistant', content='Caricamento e indicizzazione documenti...').send()
            await upload_files(message.elements)
            return

        question = message.content.strip()
        if not question:
            return
        if db.collection.count() == 0:
            await cl.Message(author='system_assistant', content='Database vuoto. Carica un curriculum o usa Reindex Database.').send()
            return
        results = db.query(question)
        if not results['documents'] or not results['documents'][0]:
            await cl.Message(author='system_assistant', content='Non ho trovato curriculum pertinenti.').send()
            return
        filename = results['metadatas'][0][0]['source']
        lines = DocumentProcessor.read_first_lines(os.path.join(Config.DOCUMENTS_DIR, filename), 200)
        context = f"NOME FILE: {filename}\nCONTENUTO DEL CURRICULUM:\n" + '\n'.join(lines) + '\nFRAMMENTO RILEVANTE:\n' + results['documents'][0][0]
        prompt = LLMHelper.create_prompt(context, question)
        messages = [{'role': 'system', 'content': SYSTEM_PROMPT}, {'role': 'user', 'content': prompt}]
        response = cl.Message(author='hr_assistant', content='')
        await response.send()
        for chunk in LLMHelper.chat(messages):
            if chunk.choices:
                token = chunk.choices[0].delta.content
                if token:
                    await response.stream_token(token)
        await response.update()
    except Exception as error:
        await cl.Message(author='system_assistant', content=f'Errore: {error}').send()