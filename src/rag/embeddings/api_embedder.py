"""Google GenAI embedding client for production-style vector generation."""

from src.config.google_auth import build_genai_client
from src.config.google_auth import is_google_auth_ready
from src.logging_setup import get_logger

logger = get_logger("rag.embeddings.api")


def embed_text_batch_with_api(
    texts: list,
    settings: dict,
) -> list:
    """
    Embed a batch of texts using Google GenAI.

    Supports:
    - Vertex AI service account auth
    - Gemini API key auth

    Args:
        texts: List of chunk texts to embed.
        settings: Application settings.

    Returns:
        List of embedding vectors in the same order as input texts.
    """
    if not texts:
        return []

    if not is_google_auth_ready(settings):
        raise ValueError(
            "API embeddings require Google auth. "
            "Set GOOGLE_API_KEY or configure Vertex AI with "
            "GOOGLE_APPLICATION_CREDENTIALS."
        )

    client = build_genai_client(settings)
    model_name = settings["rag"]["embedding_model"]

    response = client.models.embed_content(
        model=model_name,
        contents=texts,
    )

    if len(response.embeddings) != len(texts):
        raise ValueError(
            "Embedding API returned a different number of vectors than inputs."
        )

    vectors = []
    for embedding in response.embeddings:
        if embedding.values is None:
            raise ValueError("Embedding API returned an empty vector.")
        vectors.append([round(value, 6) for value in embedding.values])

    auth_mode = "vertex_ai" if settings["adk"]["use_vertex_ai"] else "api_key"
    logger.info(
        "API embedding batch completed. auth=%s model=%s batch_size=%d dimensions=%d",
        auth_mode,
        model_name,
        len(texts),
        len(vectors[0]) if vectors else 0,
    )
    return vectors
