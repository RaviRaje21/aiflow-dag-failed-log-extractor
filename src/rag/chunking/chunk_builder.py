"""Build chunk records from loaded documents."""

from src.rag.chunking.splitters import slugify_text
from src.rag.chunking.splitters import split_dag_source_into_blocks
from src.rag.chunking.splitters import split_text_by_char_size


def build_chunk_record(
    document: dict,
    chunk_text: str,
    chunk_index: int,
    split_method: str,
) -> dict:
    """Create one chunk dictionary with metadata for later embedding."""
    section_title = document.get("section_title", "")
    section_slug = slugify_text(section_title)
    source_type = document["source_type"]
    document_id = document["document_id"]

    chunk_id = f"{source_type}:{document_id}:{section_slug}:{chunk_index}"

    return {
        "chunk_id": chunk_id,
        "source_type": source_type,
        "source_path": document["source_path"],
        "document_id": document_id,
        "section_title": section_title,
        "chunk_index": chunk_index,
        "split_method": split_method,
        "text": chunk_text,
        "char_count": len(chunk_text),
        "metadata": dict(document.get("metadata", {})),
    }


def chunk_runbook_document(document: dict, chunk_size: int, chunk_overlap: int) -> list:
    """Chunk a runbook section document using size-based splitting."""
    text_parts = split_text_by_char_size(
        text=document["text"],
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    return [
        build_chunk_record(
            document=document,
            chunk_text=text_part,
            chunk_index=index,
            split_method="runbook_section_char",
        )
        for index, text_part in enumerate(text_parts)
    ]


def chunk_dag_document(document: dict, chunk_size: int, chunk_overlap: int) -> list:
    """Chunk a DAG source document using logical blocks plus size splitting."""
    blocks = split_dag_source_into_blocks(document["text"])
    chunks = []
    chunk_index = 0

    for block_text in blocks:
        text_parts = split_text_by_char_size(
            text=block_text,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        for text_part in text_parts:
            chunks.append(
                build_chunk_record(
                    document=document,
                    chunk_text=text_part,
                    chunk_index=chunk_index,
                    split_method="dag_logical_block",
                )
            )
            chunk_index += 1

    return chunks


def chunk_knowledge_base_document(
    document: dict,
    chunk_size: int,
    chunk_overlap: int,
) -> list:
    """Chunk a knowledge base article using size-based splitting."""
    text_parts = split_text_by_char_size(
        text=document["text"],
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    return [
        build_chunk_record(
            document=document,
            chunk_text=text_part,
            chunk_index=index,
            split_method="knowledge_article_char",
        )
        for index, text_part in enumerate(text_parts)
    ]


def chunk_document(document: dict, chunk_size: int, chunk_overlap: int) -> list:
    """Chunk one loaded document based on its source type."""
    source_type = document["source_type"]

    if source_type == "runbook":
        return chunk_runbook_document(document, chunk_size, chunk_overlap)

    if source_type == "dag":
        return chunk_dag_document(document, chunk_size, chunk_overlap)

    if source_type == "knowledge_base":
        return chunk_knowledge_base_document(document, chunk_size, chunk_overlap)

    raise ValueError(f"Unsupported document source_type: {source_type}")


def chunk_documents(documents: list, chunk_size: int, chunk_overlap: int) -> list:
    """Chunk a list of loaded documents."""
    all_chunks = []
    for document in documents:
        all_chunks.extend(chunk_document(document, chunk_size, chunk_overlap))
    return all_chunks
