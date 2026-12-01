
import os
import chainlit as cl

from hr_assistant.document_processor import DocumentProcessor
from hr_assistant.database import Database
from hr_assistant.config import Config
from hr_assistant.utils import LLMHelper


# Inizializziamo il database
db = Database()

# Sincronizziamo automaticamente i curriculum all'avvio
added, updated, removed = DocumentProcessor.process_documents(db)

print(
    f"Document sync complete: {added} added, "
    f"{updated} updated, {removed} removed",
    flush=True
)


# PULSANTE: STATISTICHE DATABASE
@cl.action_callback("db_stats")
async def on_db_stats(action: cl.Action):

    db_info = db.get_stats()

    response = await LLMHelper.get_db_stats(db_info)

    await cl.Message(content=response).send()


# PULSANTE: REINDEX DATABASE
@cl.action_callback("db_reindex")
async def on_db_reindex(action: cl.Action):

    added, updated, removed = DocumentProcessor.process_documents(db)

    message = (
        f"DB reindicizzato con successo!\n\n"
        f"Curriculum aggiunti: {added}\n"
        f"Curriculum aggiornati: {updated}\n"
        f"Curriculum eliminati: {removed}"
    )

    await cl.Message(content=message).send()


# AVVIO CHAT
@cl.on_chat_start
async def start():

    # Creiamo i due pulsanti
    actions = [
        cl.Action(
            name="db_stats",
            icon="mouse-pointer-click",
            payload={"value": "db_stats"},
            label="Statistiche Database",
        ),
        cl.Action(
            name="db_reindex",
            icon="mouse-pointer-click",
            payload={"value": "db_reindex"},
            label="Reindex Database",
        )
    ]

    await cl.Message(
        content="Informazioni del sistema:",
        actions=actions
    ).send()

    # Inizializziamo la conversazione
    cl.user_session.set(
        "messages",
        [
            {
                "role": "system",
                "content": """
                    Sei un assistente specializzato nel mondo HR,
                    rispondi in modo professionale, sintetico e pragmatico.
                    Il tuo ruolo è individuare il candidato ideale
                    rispetto alle richieste dell'utente.
                """,
            }
        ],
    )


# GESTIONE DOMANDE UTENTE
@cl.on_message
async def handle_message(message: cl.Message):

    try:
        print("DEBUG 1: domanda ricevuta", flush=True)

        user_question = message.content

        results = db.query(user_question)

        print("DEBUG 2: ricerca ChromaDB completata", flush=True)

        # Controlliamo se il database ha trovato risultati
        if not results["documents"] or not results["documents"][0]:
            await cl.Message(
                content="Non ho trovato curriculum pertinenti alla tua richiesta."
            ).send()
            return

        filename = results["metadatas"][0][0]["source"]

        context_lines = DocumentProcessor.read_first_lines(
            os.path.join(Config.DOCUMENTS_DIR, filename), 10
        )

        print("DEBUG 3: curriculum letto", flush=True)

        context = (
            f"INFORMAZIONI INIZIALI DEL CURRICULUM:\n"
            f"{chr(10).join(context_lines)}\n\n"
            f"CONTENUTO PIU' SIGNIFICATIVO:\n"
            f"{results['documents'][0][0]}\n\n"
            f"NOME FILE: {filename}"
        )

        prompt = LLMHelper.create_prompt(context, user_question)

        messages = cl.user_session.get("messages", [])
        messages.append({"role": "user", "content": prompt})

        response_message = cl.Message(content="")
        await response_message.send()

        print("DEBUG 4: avvio chiamata LLM", flush=True)

        stream = LLMHelper.chat(messages)

        for chunk in stream:
            content = chunk.choices[0].delta.content

            if content:
                await response_message.stream_token(content)

        print("DEBUG 5: streaming terminato", flush=True)

        messages.append(
            {"role": "assistant", "content": response_message.content}
        )

        await response_message.update()

        cl.user_session.set("messages", messages)

    except Exception as e:
        error_message = f"An error occurred: {str(e)}"

        await cl.Message(content=error_message).send()

        print("ERRORE:", error_message, flush=True)
