"""
Handles turning an uploaded PDF into searchable chunks inside a persisted
Chroma vector store.
"""
import os
from langchain_community.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma

from backend.config import settings
from backend.rag.llm import get_embeddings

_vectorstore = None  # module-level cache


def get_vectorstore() -> Chroma:
    """Lazily creates (or loads) the persisted Chroma collection."""
    global _vectorstore
    if _vectorstore is None:
        _vectorstore = Chroma(
            collection_name=settings.COLLECTION_NAME,
            embedding_function=get_embeddings(),
            persist_directory=settings.CHROMA_PERSIST_DIR,
        )
    return _vectorstore


def ingest_pdf(file_path: str, original_filename: str) -> int:
    """
    Loads a PDF, splits it into overlapping chunks, tags each chunk with
    source metadata (filename + page number), and adds it to the vector store.

    Returns the number of chunks indexed.
    """
    loader = PyPDFLoader(file_path)
    pages = loader.load()  # one Document per page, with page metadata

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=150,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_documents(pages)

    for chunk in chunks:
        chunk.metadata["source_type"] = "pdf"
        chunk.metadata["filename"] = original_filename
        # PyPDFLoader gives 0-indexed pages; store as human-friendly 1-indexed
        chunk.metadata["page"] = chunk.metadata.get("page", 0) + 1

    store = get_vectorstore()
    store.add_documents(chunks)

    # Newer chromadb PersistentClient versions auto-persist on write and have
    # removed/deprecated the explicit .persist() method. Call it only if it
    # still exists, so this works across chromadb versions.
    if hasattr(store, "persist"):
        try:
            store.persist()
        except Exception:
            pass  # already auto-persisted by the underlying PersistentClient

    return len(chunks)


def save_upload_to_disk(file_bytes: bytes, filename: str) -> str:
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    path = os.path.join(settings.UPLOAD_DIR, filename)
    with open(path, "wb") as f:
        f.write(file_bytes)
    return path
