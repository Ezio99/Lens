"""Index RAG documents from rag_docs/ into ChromaDB via LlamaIndex.

Usage:
    python -m ingestion.index_rag                        # index all collections
    python -m ingestion.index_rag --collection schema_metadata  # index one

Re-running clears and rebuilds the target collection(s).
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import chromadb
from llama_index.core import SimpleDirectoryReader, VectorStoreIndex
from llama_index.core.node_parser import SentenceSplitter
from llama_index.embeddings.openai import OpenAIEmbedding
from llama_index.vector_stores.chroma import ChromaVectorStore
from llama_index.core import StorageContext
from chromadb.api import ClientAPI

from config import settings

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger(__name__)

RAG_DOCS_DIR = Path(__file__).parent.parent / "rag_docs"

# Maps collection name → source markdown file(s)
# insight_history is excluded — written at runtime by the Explorer Agent
COLLECTIONS: dict[str, list[Path]] = {
    "schema_metadata": [RAG_DOCS_DIR / "schema_metadata.md"],
    "kpi_definitions": [RAG_DOCS_DIR / "kpi_definitions.md"],
    "domain_glossary": [RAG_DOCS_DIR / "domain_glossary.md"],
    "seasonality_context": [RAG_DOCS_DIR / "seasonality_context.md"],
}

CHUNK_SIZE = 512
CHUNK_OVERLAP = 50
EMBEDDING_MODEL = "text-embedding-3-small"


def index_collection(name: str, doc_paths: list[Path], chroma_client: ClientAPI) -> None:
    logger.info("Indexing collection '%s' from %d file(s)...", name, len(doc_paths))

    for path in doc_paths:
        if not path.exists():
            logger.error("Source file not found: %s", path)
            sys.exit(1)

    # Clear existing collection so re-runs are idempotent
    try:
        chroma_client.delete_collection(name)
        logger.debug("Deleted existing collection '%s'", name)
    except Exception:
        pass  # collection didn't exist yet

    chroma_collection = chroma_client.get_or_create_collection(name)

    embed_model = OpenAIEmbedding(
        model=EMBEDDING_MODEL,
        api_key=settings.OPENAI_API_KEY,
    )

    splitter = SentenceSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)

    vector_store = ChromaVectorStore(chroma_collection=chroma_collection)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    documents = SimpleDirectoryReader(input_files=doc_paths).load_data()

    VectorStoreIndex.from_documents(
        documents,
        storage_context=storage_context,
        embed_model=embed_model,
        transformations=[splitter],
        show_progress=True,
    )

    node_count = chroma_collection.count()
    logger.info("Collection '%s' indexed: %d chunks", name, node_count)


def main() -> None:
    parser = argparse.ArgumentParser(description="Index RAG docs into ChromaDB")
    parser.add_argument(
        "--collection",
        choices=list(COLLECTIONS.keys()),
        help="Index a single collection (default: all)",
    )
    args = parser.parse_args()

    chroma_client = chromadb.PersistentClient(path=settings.CHROMA_PERSIST_PATH)

    targets = (
        {args.collection: COLLECTIONS[args.collection]}
        if args.collection
        else COLLECTIONS
    )

    for name, paths in targets.items():
        index_collection(name, paths, chroma_client)

    logger.info("Done. %d collection(s) indexed.", len(targets))


if __name__ == "__main__":
    main()
