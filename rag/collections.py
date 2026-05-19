"""ChromaDB collection access. Single point of client instantiation."""

import chromadb
from chromadb import Collection, PersistentClient
from chromadb.api import ClientAPI

from config import settings

_client: ClientAPI | None = None


def _get_client() -> ClientAPI:
    global _client
    if _client is None:
        _client = PersistentClient(path=settings.CHROMA_PERSIST_PATH)
    return _client


def get_collection(name: str) -> Collection:
    return _get_client().get_collection(name)


def get_or_create_collection(name: str) -> Collection:
    return _get_client().get_or_create_collection(name)
