from collections import Counter
from dataclasses import dataclass
import math
import re
import unicodedata

from enxuto.chunking import Chunk

# Parâmetros de retrieval híbrido calibrados no chatbot da MC1
BM25_K1 = 1.2
BM25_B = 0.75
RRF_K = 60
TOP_K = 3

# Referência de produção (MC1 com embeddings densos Vertex AI + pgvector):
# on-topic ~0.77-0.81 vs off-topic ~0.57-0.63 -> piso semântico = 0.70.
# Em produção, o TF-IDF local abaixo é trocado por embeddings reais + pgvector.
PROD_EMBEDDING_THRESHOLD = 0.70

# Limiar local para o stand-in TF-IDF recalibrado empiricamente sobre kb/ (37 tópicos / 75 chunks):
# - Bateria on-topic (saudações, identidade/função, serviços e catálogo): min=0.1552 | max=0.5495 (100% Top-1 corretos)
# - Bateria off-topic (12 perguntas, incl. "Quem descobriu o Brasil?" e "pneu furado"): min=0.0000 | max=0.1433
# Ponto de separação limpo no vão (0.1433 .. 0.1552) -> LOCAL_TFIDF_THRESHOLD = 0.15.
LOCAL_TFIDF_THRESHOLD = 0.15

_STOPWORDS_PT = frozenset(
    {
        "a", "o", "as", "os", "um", "uma", "uns", "umas",
        "de", "da", "do", "das", "dos", "em", "na", "no", "nas", "nos",
        "por", "pelo", "pela", "pelos", "pelas", "para", "pra", "com", "sem", "sob", "sobre", "entre",
        "e", "ou", "mas", "se", "que", "qual", "quais", "como", "quando",
        "onde", "quanto", "quanta", "quantos", "quantas",
        "eu", "tu", "ele", "ela", "nos", "vos", "eles", "elas",
        "voce", "voces", "meu", "minha", "meus", "minhas", "seu", "sua",
        "este", "esta", "esse", "essa", "isso", "isto", "aquele", "aquela",
        "desse", "dessa", "neste", "nesta", "num", "numa",
        "ser", "estar", "ter", "haver", "fazer", "faco", "posso", "pode",
        "tem", "tenho", "esta", "estao", "sao", "foi", "era", "vai", "vou", "dao",
        "sim", "nao", "mais", "menos", "muito", "muita", "ja", "ainda",
        "aqui", "la", "ai", "so", "tambem", "ate", "me", "te", "se", "lhe",
    }
)


@dataclass(frozen=True)
class SearchResult:
    """Resultado ranqueado de um chunk com os scores individuais e fundidos."""

    chunk: Chunk
    rrf_score: float
    bm25_score: float
    tfidf_score: float


_PT_SUFFIXES = (
    "amentos", "imentos", "amento", "imento",
    "acoes", "icoes", "acao", "icao",
    "ando", "endo", "indo",
    "ados", "adas", "idos", "idas", "ado", "ada", "ido", "ida",
    "ear", "eio", "ar", "er", "ir",
    "es", "os", "as", "s", "a", "o", "e",
)


def _stem_pt(token: str) -> str:
    """Redução leve de sufixos PT-BR em Python puro para casar flexões (ex.: rastrear/rastreio, pagando/pagamento)."""
    for suffix in _PT_SUFFIXES:
        min_root = 3 if len(suffix) >= 4 else 4
        if token.endswith(suffix) and len(token) - len(suffix) >= min_root:
            return token[: -len(suffix)]
    return token


_PII_MARKER_RE = re.compile(r"\[(?:CPF|CARTAO|EMAIL|TELEFONE)\]", re.IGNORECASE)


def tokenize(text: str) -> list[str]:
    """Normaliza PT-BR: minúsculas, sem acentos (NFD), sem marcadores PII, sem stopwords e radicalização leve."""
    without_pii_markers = _PII_MARKER_RE.sub(" ", text)
    normalized = unicodedata.normalize("NFD", without_pii_markers.lower())
    without_accents = "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")
    raw_tokens = re.findall(r"[a-z0-9]+", without_accents)
    return [_stem_pt(tok) for tok in raw_tokens if len(tok) >= 2 and tok not in _STOPWORDS_PT]


class Retriever:
    """Retrieval híbrido em Python puro: BM25 + TF-IDF cosseno + RRF + Portão RAG."""

    def __init__(
        self,
        chunks: list[Chunk],
        *,
        k1: float = BM25_K1,
        b: float = BM25_B,
        rrf_k: int = RRF_K,
        top_k: int = TOP_K,
        threshold: float = LOCAL_TFIDF_THRESHOLD,
    ) -> None:
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self.rrf_k = rrf_k
        self.top_k = top_k
        self.threshold = threshold

        self._doc_tokens: list[list[str]] = [tokenize(c.text) for c in chunks]
        self._doc_tfs: list[Counter[str]] = [Counter(tokens) for tokens in self._doc_tokens]
        # BM25F leve: dá peso 2x aos termos do título Markdown ('# ...') apenas no BM25,
        # priorizando o tópico principal (ex.: '# Troca de Tamanho') sem alterar o piso TF-IDF do portão RAG.
        self._bm25_tfs: list[Counter[str]] = []
        for c, tokens in zip(chunks, self._doc_tokens):
            first_line = c.text.splitlines()[0] if c.text.splitlines() else ""
            title_tokens = tokenize(first_line[2:]) if first_line.startswith("# ") else []
            self._bm25_tfs.append(Counter(tokens + title_tokens))
        self._doc_lengths: list[int] = [sum(tf.values()) for tf in self._bm25_tfs]
        self._num_docs: int = len(chunks)
        self._avgdl: float = (
            sum(self._doc_lengths) / self._num_docs if self._num_docs else 0.0
        )

        # Frequência em documentos (df) por termo
        self._df: Counter[str] = Counter()
        for tf in self._doc_tfs:
            for term in tf:
                self._df[term] += 1

        # Pré-calcula vetores TF-IDF e normas L2 dos chunks (stand-in local de embeddings)
        self._tfidf_vectors: list[dict[str, float]] = []
        self._tfidf_norms: list[float] = []
        for tf in self._doc_tfs:
            vec = {term: count * self._tfidf_idf(term) for term, count in tf.items()}
            norm = math.sqrt(sum(weight * weight for weight in vec.values()))
            self._tfidf_vectors.append(vec)
            self._tfidf_norms.append(norm)

    def _bm25_idf(self, term: str) -> float:
        df = self._df.get(term, 0)
        return math.log(((self._num_docs - df + 0.5) / (df + 0.5)) + 1.0)

    def _tfidf_idf(self, term: str) -> float:
        # IDF suavizado; termos fora do vocabulário (df=0) mantêm peso alto na norma da query,
        # evitando que perguntas off-topic com 1 palavra genérica furem o portão RAG.
        df = self._df.get(term, 0)
        return math.log((self._num_docs + 1.0) / (df + 1.0)) + 1.0

    def _score_bm25(self, query_tokens: list[str]) -> list[float]:
        scores = [0.0] * self._num_docs
        if not query_tokens or self._avgdl == 0.0:
            return scores

        unique_terms = set(query_tokens)
        for idx, tf in enumerate(self._bm25_tfs):
            doc_len = self._doc_lengths[idx]
            norm_factor = self.k1 * (1.0 - self.b + self.b * (doc_len / self._avgdl))
            total = 0.0
            for term in unique_terms:
                freq = tf.get(term, 0)
                if freq == 0:
                    continue
                total += self._bm25_idf(term) * ((freq * (self.k1 + 1.0)) / (freq + norm_factor))
            scores[idx] = total
        return scores

    def _score_tfidf(self, query_tokens: list[str]) -> list[float]:
        scores = [0.0] * self._num_docs
        if not query_tokens:
            return scores

        query_tf = Counter(query_tokens)
        query_vec = {term: count * self._tfidf_idf(term) for term, count in query_tf.items()}
        query_norm = math.sqrt(sum(weight * weight for weight in query_vec.values()))
        if query_norm == 0.0:
            return scores

        for idx, doc_vec in enumerate(self._tfidf_vectors):
            doc_norm = self._tfidf_norms[idx]
            if doc_norm == 0.0:
                continue
            dot = sum(
                q_weight * doc_vec[term]
                for term, q_weight in query_vec.items()
                if term in doc_vec
            )
            scores[idx] = dot / (query_norm * doc_norm)
        return scores

    def search_unfiltered(self, query: str) -> list[SearchResult]:
        """Executa BM25 + TF-IDF + RRF sem aplicar o portão RAG (útil para calibração)."""
        if not self.chunks:
            return []

        query_tokens = tokenize(query)
        if not query_tokens:
            return []

        bm25_scores = self._score_bm25(query_tokens)
        tfidf_scores = self._score_tfidf(query_tokens)

        bm25_ranking = sorted(
            (idx for idx, s in enumerate(bm25_scores) if s > 0.0),
            key=lambda i: bm25_scores[i],
            reverse=True,
        )
        tfidf_ranking = sorted(
            (idx for idx, s in enumerate(tfidf_scores) if s > 0.0),
            key=lambda i: tfidf_scores[i],
            reverse=True,
        )

        rrf_scores: dict[int, float] = {}
        for rank, idx in enumerate(bm25_ranking, start=1):
            rrf_scores[idx] = rrf_scores.get(idx, 0.0) + 1.0 / (self.rrf_k + rank)
        for rank, idx in enumerate(tfidf_ranking, start=1):
            rrf_scores[idx] = rrf_scores.get(idx, 0.0) + 1.0 / (self.rrf_k + rank)

        ordered = sorted(
            rrf_scores.keys(),
            key=lambda i: (rrf_scores[i], bm25_scores[i], tfidf_scores[i]),
            reverse=True,
        )

        return [
            SearchResult(
                chunk=self.chunks[idx],
                rrf_score=round(rrf_scores[idx], 6),
                bm25_score=round(bm25_scores[idx], 4),
                tfidf_score=round(tfidf_scores[idx], 4),
            )
            for idx in ordered[: self.top_k]
        ]

    def search(self, query: str) -> list[SearchResult]:
        """Busca híbrida com Portão RAG: sem trecho acima do limiar, retorna lista vazia."""
        candidates = self.search_unfiltered(query)
        if not candidates:
            return []

        # Portão RAG: verifica o melhor score semântico (TF-IDF cosseno) contra o piso local
        best_semantic = max(result.tfidf_score for result in candidates)
        if best_semantic < self.threshold:
            return []

        return candidates
