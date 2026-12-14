"""Pipeline RAG: carga del corpus, chunking por secciones, indexación híbrida y recuperación.

- Chunking estructural por encabezados Markdown (`##`), conservando título y sección
  como contexto del chunk (sesiones 4 y 12).
- Recuperación híbrida: denso (ChromaDB + sentence-transformers multilingüe, como en la
  sesión 4) + léxico (BM25) fusionados con Reciprocal Rank Fusion.
- Filtro/boost por metadatos de producto cuando el router identificó el producto.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, asdict
from functools import lru_cache
from pathlib import Path
from typing import Optional

from rank_bm25 import BM25Okapi

import json

from .config import API_DATA, CORPUS_DIR, INDEX_DIR, get_settings

STOPWORDS = set("""a al algo como con cual cuales cuando de del desde donde el ella ellos en entre es esa ese eso esta este esto
estos fue ha hay la las le les lo los mas me mi mis muy no nos o para pero por que se si sin sobre su sus te tiene tu tus
un una uno unos y ya yo qué cuál cuánto cuanto cuánta puedo necesito quiero hola favor ser son está están mi mí""".split())


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def tokenize(text: str) -> list[str]:
    toks = re.findall(r"[a-z0-9ñ]+", normalize(text))
    return [t for t in toks if t not in STOPWORDS and len(t) > 1]


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    titulo: str
    tipo: str
    categoria: str
    product_ids: str
    section: str
    version: str
    vigencia: str
    source_file: str
    text: str


def _parse_front_matter(raw: str) -> tuple[dict, str]:
    meta: dict[str, str] = {}
    if raw.startswith("---"):
        _, fm, body = raw.split("---", 2)
        for line in fm.strip().splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip().strip('"')
        return meta, body
    return meta, raw


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", normalize(s)).strip("-")[:40]


def _product_names() -> list[tuple[str, str]]:
    """(nombre normalizado, product_id) del catálogo, del nombre más largo al más corto."""
    try:
        cat = json.loads(API_DATA.read_text(encoding="utf-8"))["productos"]
    except (OSError, KeyError, ValueError):
        return []
    return sorted(((normalize(p["nombre"]), pid) for pid, p in cat.items()), key=lambda x: -len(x[0]))


def _section_product(section: str, doc_pids: str, names: list[tuple[str, str]]) -> str:
    """En documentos que cubren varios productos, una sección titulada con el nombre de uno se asigna a ese producto."""
    if "," not in doc_pids:
        return doc_pids
    title = f" {normalize(section)} "
    for name, pid in names:  # el nombre más largo gana ("visa clasica latam pass" antes que "visa clasica")
        if pid in {x.strip() for x in doc_pids.split(",")} and re.search(rf"\b{re.escape(name)}\b", title):
            return pid
    return doc_pids


def load_chunks(corpus_dir: Path = CORPUS_DIR) -> list[Chunk]:
    chunks: list[Chunk] = []
    names = _product_names()
    seen: set[str] = set()
    for path in sorted(corpus_dir.glob("*.md")):
        meta, body = _parse_front_matter(path.read_text(encoding="utf-8"))
        sections = re.split(r"^## ", body, flags=re.M)
        for sec in sections[1:]:
            title, _, content = sec.partition("\n")
            content = content.strip()
            if not content:
                continue
            text = f"{meta.get('titulo', path.stem)} — {title.strip()}\n{content}"
            chunk_id, n = f"{meta['doc_id']}#{_slug(title)}", 2
            while chunk_id in seen:  # títulos largos que coinciden en los primeros 40 caracteres
                chunk_id, n = f"{meta['doc_id']}#{_slug(title)}-{n}", n + 1
            seen.add(chunk_id)
            chunks.append(Chunk(
                chunk_id=chunk_id,
                doc_id=meta["doc_id"],
                titulo=meta.get("titulo", ""),
                tipo=meta.get("tipo", ""),
                categoria=meta.get("categoria", ""),
                product_ids=_section_product(title, meta.get("product_id", "general"), names),
                section=title.strip(),
                version=meta.get("version", ""),
                vigencia=meta.get("vigencia", ""),
                source_file=path.name,
                text=text,
            ))
    return chunks


def corpus_hash(chunks: list[Chunk]) -> str:
    h = hashlib.sha256()
    for c in chunks:
        h.update(c.chunk_id.encode())
        h.update(c.text.encode())
    return h.hexdigest()[:16]


class HybridRetriever:
    COLLECTION = "banco_aurora_kb"

    def __init__(self, use_dense: bool = True):
        self.settings = get_settings()
        self.chunks = load_chunks()
        self.by_id = {c.chunk_id: c for c in self.chunks}
        self.bm25 = BM25Okapi([tokenize(c.text) for c in self.chunks])
        self.dense_ok = False
        self.dense_error = ""
        if use_dense:
            try:
                self._init_dense()
                self.dense_ok = True
            except Exception as exc:  # Degradación controlada a BM25
                self.dense_error = f"{type(exc).__name__}: {exc}"
                print(f"[rag] Recuperación densa no disponible, se usa solo BM25 -> {self.dense_error}")

    # ------------------------------------------------------------------ denso
    def _init_dense(self):
        import chromadb
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(self.settings.embedding_model)
        INDEX_DIR.mkdir(parents=True, exist_ok=True)
        client = chromadb.PersistentClient(path=str(INDEX_DIR))
        h = corpus_hash(self.chunks)
        try:
            col = client.get_collection(self.COLLECTION)
            if (col.metadata or {}).get("corpus_hash") != h or col.count() != len(self.chunks):
                client.delete_collection(self.COLLECTION)
                raise ValueError("índice desactualizado")
        except Exception:
            col = client.create_collection(self.COLLECTION, metadata={"hnsw:space": "cosine", "corpus_hash": h,
                                                                       "embedding_model": self.settings.embedding_model})
            emb = self.model.encode([c.text for c in self.chunks], normalize_embeddings=True).tolist()
            col.add(
                ids=[c.chunk_id for c in self.chunks],
                documents=[c.text for c in self.chunks],
                embeddings=emb,
                metadatas=[{k: v for k, v in asdict(c).items() if k != "text"} for c in self.chunks],
            )
        self.collection = col

    def _dense(self, query: str, n: int) -> dict[str, float]:
        q = self.model.encode([query], normalize_embeddings=True).tolist()
        res = self.collection.query(query_embeddings=q, n_results=min(n, len(self.chunks)),
                                    include=["distances"])
        return {cid: 1 - d for cid, d in zip(res["ids"][0], res["distances"][0])}

    # --------------------------------------------------------------- búsqueda
    def search(self, query: str, top_k: Optional[int] = None,
               product_ids: Optional[list[str]] = None,
               extra_queries: Optional[list[str]] = None, strict: bool = False) -> list[dict]:
        top_k = top_k or self.settings.top_k
        pool = max(60, top_k * 10)  # candidatos por recuperador (el corpus pasó de 17 a 31 documentos)
        rrf: dict[str, float] = {}

        # Multi-consulta: la consulta reescrita por el router + la consulta original del usuario.
        queries = [query] + [q for q in (extra_queries or []) if q and q != query]
        bm_norm: dict[str, float] = {}
        dense: dict[str, float] = {}
        for q in queries:
            bm = self.bm25.get_scores(tokenize(q))
            bm_rank = sorted(range(len(bm)), key=lambda i: bm[i], reverse=True)[:pool]
            bm_max = max(bm) if len(bm) and max(bm) > 0 else 1.0
            for r, i in enumerate(bm_rank):
                if bm[i] > 0:
                    cid = self.chunks[i].chunk_id
                    rrf[cid] = rrf.get(cid, 0) + 0.7 / (60 + r)  # BM25 pesa 0.7: con 31 documentos, términos comunes (cuotas, tarjeta) desplazaban fragmentos semánticamente mejores
                    bm_norm[cid] = max(bm_norm.get(cid, 0.0), bm[i] / bm_max)
            if self.dense_ok:
                dq = self._dense(q, pool)
                for r, (cid, sim) in enumerate(sorted(dq.items(), key=lambda x: x[1], reverse=True)):
                    rrf[cid] = rrf.get(cid, 0) + 1 / (60 + r)
                    dense[cid] = max(dense.get(cid, -1.0), sim)

        # Filtro estricto: solo fragmentos de esos productos (p. ej. la ficha de cada opción a comparar)
        # (comparación exacta de ids: "visa_clasica" no debe coincidir con "visa_clasica_latam")
        def matches(cid: str) -> bool:
            return bool(set(product_ids) & {x.strip() for x in self.by_id[cid].product_ids.split(",")})

        if strict and product_ids:
            rrf = {cid: s for cid, s in rrf.items() if matches(cid)}
        # Boost por metadatos de producto identificado por el router
        elif product_ids:
            for cid in list(rrf):
                if matches(cid):
                    rrf[cid] *= 1.35

        ranked = sorted(rrf.items(), key=lambda x: x[1], reverse=True)[:top_k]
        out = []
        for rank, (cid, score) in enumerate(ranked, 1):
            c = self.by_id[cid]
            relevance = dense.get(cid) if self.dense_ok else bm_norm.get(cid, 0.0)
            out.append({
                "rank": rank, "chunk_id": cid, "doc_id": c.doc_id, "titulo": c.titulo,
                "section": c.section, "tipo": c.tipo, "version": c.version, "vigencia": c.vigencia,
                "text": c.text, "rrf_score": round(score, 5),
                "dense_sim": round(dense[cid], 4) if cid in dense else None,
                "bm25_norm": round(bm_norm.get(cid, 0.0), 4),
                "relevance": round(relevance or 0.0, 4),
            })
        return out


@lru_cache(maxsize=1)
def get_retriever() -> HybridRetriever:
    return HybridRetriever(use_dense=get_settings().embedding_model.lower() != "none")
