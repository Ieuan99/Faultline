"""A deliberately flawed mini-RAG pipeline for trying Faultline out."""


def query(question: str) -> dict:
    """Return {"answer": str, "chunks": list[str]} for a question."""
    raise NotImplementedError
