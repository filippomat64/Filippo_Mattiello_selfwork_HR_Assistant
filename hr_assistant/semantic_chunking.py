
import re
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from .custom_embedding import CustomEmbeddingFunction


class SemanticChunking:

    def __init__(
        self,
        breakpoint_percentile=70,
        buffer_size=1,
        embedding_function=None
    ):
        self.embedding_function = (
            embedding_function or CustomEmbeddingFunction()
        )

        self.breakpoint_percentile = breakpoint_percentile
        self.buffer_size = buffer_size


    def _split_into_sentences(self, text):

        sentences = re.split(r"(?<=[.!?])\s+", text.strip())

        if len(sentences) == 1 and len(text) > 100:
            sentences = re.split(r"(?<=[.!?;:])\s+|\n+", text)

            if len(sentences) == 1:
                sentences = text.split(",")

        return [
            s.strip() for s in sentences if s.strip()
        ]    

    def _process_sentences(self, text):

        # Dividiamo il testo in frasi
        raw_sentences = self._split_into_sentences(text)

        sentences = [
            {"sentence": sentence.strip(), "index": i}
            for i, sentence in enumerate(raw_sentences)
            if sentence.strip()
        ]

        # Aggiungiamo il contesto delle frasi vicine
        for i, current in enumerate(sentences):

            context_range = range(
                max(0, i - self.buffer_size),
                min(len(sentences), i + self.buffer_size + 1)
            )

            current["combined_sentence"] = " ".join(
                sentences[j]["sentence"]
                for j in context_range
            )

        return sentences

    def _calculate_distances(self, sentences):

        embeddings = self.embedding_function(
            [s["combined_sentence"] for s in sentences]
        )

        distances = []

        for i in range(len(embeddings) - 1):

            distance = 1 - cosine_similarity(
                [embeddings[i]],
                [embeddings[i + 1]]
            )[0][0]

            distances.append(distance)

        return distances

    def chunk_text(self, text):

        sentences = self._process_sentences(text)

        # Gestiamo i testi con zero o una frase
        if len(sentences) <= 1:
            return [
                s["sentence"] for s in sentences
            ]

        distances = self._calculate_distances(sentences)

        # Calcoliamo la soglia per individuare i cambiamenti
        threshold = np.percentile(
            distances,
            self.breakpoint_percentile
        )

        # Individuiamo i punti in cui dividere il testo
        split_points = [
            i for i, distance in enumerate(distances)
            if distance > threshold
        ]

        chunks = []
        start = 0

        # Creiamo i chunk in base ai punti individuati
        for point in split_points + [len(sentences) - 1]:

            chunk = " ".join(
                s["sentence"]
                for s in sentences[start:point + 1]
            )

            if chunk.strip():
                chunks.append(chunk.strip())

            start = point + 1

        return chunks
