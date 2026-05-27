"""RAG retrieval interface for agents."""

import logging
from pathlib import Path

from llama_index.core import VectorStoreIndex
from llama_index.embeddings.openai import OpenAIEmbedding
from llama_index.vector_stores.chroma import ChromaVectorStore
from llama_index.core import StorageContext

from config import settings
from rag.collections import get_collection

logger = logging.getLogger(__name__)

_SCHEMA_PATH = Path(__file__).parent.parent / "rag_docs" / "schema_metadata.md"

EMBEDDING_MODEL = "text-embedding-3-small"

_embed_model = OpenAIEmbedding(
    model=EMBEDDING_MODEL,
    api_key=settings.OPENAI_API_KEY,
)


def _query_collection(collection_name: str, query: str, top_k: int) -> str:
    collection = get_collection(collection_name)
    vector_store = ChromaVectorStore(chroma_collection=collection)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    index = VectorStoreIndex.from_vector_store(
        vector_store,
        storage_context=storage_context,
        embed_model=_embed_model,
    )
    retriever = index.as_retriever(similarity_top_k=top_k)
    nodes = retriever.retrieve(query)
    return "\n\n".join(node.get_content() for node in nodes)


def retrieve_schema(query: str, top_k: int = 10) -> str:
    """Return the full schema metadata file.

    The Olist schema (~1.3k tokens) is small enough to always include in full,
    eliminating the RAG-miss problem where relevant table chunks aren't retrieved.
    Falls back to vector search only if the file is unavailable.
    """
    try:
        content = _SCHEMA_PATH.read_text(encoding="utf-8")
        logger.debug("retrieve_schema: read %d chars from file", len(content))
        return content
    except Exception as exc:
        logger.warning("Schema file read failed, falling back to RAG: %s", exc)
        return _query_collection("schema_metadata", query, top_k)


def retrieve_context(query: str, top_k_per_collection: int = 3) -> str:
    """
    Fetch business context relevant to the query.
    Queries kpi_definitions, domain_glossary, and seasonality_context separately,
    then concatenates results.
    Used by the narrator and Explorer ranker.
    """
    logger.debug("retrieve_context: query='%s'", query)
    context_collections = ["kpi_definitions", "domain_glossary", "seasonality_context"]
    sections: list[str] = []
    for name in context_collections:
        result = _query_collection(name, query, top_k_per_collection)
        if result.strip():
            sections.append(result)
    return "\n\n---\n\n".join(sections)


def retrieve_insight_history(top_k: int = 20) -> list[str]:
    """
    Return the top-k most relevant past insight titles for dedup.
    Uses similarity search so prompt size stays bounded regardless of collection size.
    Returns an empty list if the collection doesn't exist yet.
    """
    try:
        collection = get_collection("insight_history")
    except Exception:
        logger.debug("insight_history collection not yet created")
        return []

    if collection.count() == 0:
        return []

    results = _query_collection("insight_history", "e-commerce analytics business insights", top_k)
    return [line for line in results.split("\n\n") if line.strip()]
