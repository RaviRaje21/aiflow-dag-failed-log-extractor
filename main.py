"""
Command-line entry point for the Airflow Incident Resolution Agent.

Step 27 adds an evaluation framework for scoring workflow outputs.
"""

import argparse
import json
import sys

from src.agents.dag_context_agent import run_dag_context_agent
from src.agents.knowledge_base_agent import run_knowledge_base_agent
from src.agents.resolution_agent import run_resolution_agent
from src.agents.root_cause_agent import run_root_cause_agent
from src.agents.runbook_agent import run_runbook_agent
from src.config.settings import load_settings
from src.evaluation import run_evaluation_suite
from src.dag_context import retrieve_dag_context
from src.ingestion import ingest_incident_from_cli
from src.ingestion import ingest_incident_from_file
from src.ingestion import ingest_incident_from_stdin
from src.knowledge_base import get_knowledge_base_stats
from src.knowledge_base import initialize_knowledge_base
from src.knowledge_base import search_knowledge_base
from src.logging_setup import configure_logging
from src.logging_setup import get_logger
from src.mappings import get_dag_mapping_stats
from src.mappings import list_dag_mappings
from src.mappings import lookup_mapping_by_dag_id
from src.runbooks import lookup_runbook_by_dag_id
from src.orchestrator.workflow_plan import build_workflow_plan
from src.orchestrator.workflow_plan import create_orchestrator_summary
from src.orchestrator.workflow_runner import run_incident_workflow
from src.rag import chunk_all_documents
from src.rag import embed_all_chunks
from src.rag import get_document_chunk_stats
from src.rag import get_document_embedding_stats
from src.rag import load_document_chunks
from src.rag import build_vector_store
from src.rag import get_vector_store_stats
from src.rag import load_document_embeddings
from src.rag import retrieve_context
from src.rag import search_vector_store


def run_orchestrator_plan_only(incident: dict, settings: dict) -> dict:
    """
    Build a workflow plan without executing steps (legacy learning mode).

    Args:
        incident: Standardized incident from the ingestion layer.
        settings: Application settings from load_settings().

    Returns:
        Plan-only orchestrator summary dictionary.
    """
    logger = get_logger("orchestrator")

    logger.info(
        "Starting orchestrator plan-only mode. incident_id=%s dag_id=%s task_id=%s",
        incident.get("incident_id", ""),
        incident["dag_id"],
        incident["task_id"],
    )

    workflow_plan = build_workflow_plan(incident)
    summary = create_orchestrator_summary(incident, workflow_plan)

    if incident.get("incident_id"):
        summary["incident_id"] = incident["incident_id"]
    if incident.get("source"):
        summary["ingestion"] = {
            "source": incident["source"],
            "ingested_at": incident["ingested_at"],
            "metadata": incident["metadata"],
        }

    summary["config"] = {
        "app_env": settings["app_env"],
        "project_name": settings["project_name"],
        "log_level": settings["log_level"],
        "paths": settings["paths"],
        "logging": {
            "log_to_file": settings["logging"]["log_to_file"],
            "log_file_path": settings["logging"]["log_file_path"],
        },
        "adk": {
            "model": settings["adk"]["model"],
            "use_vertex_ai": settings["adk"]["use_vertex_ai"],
            "api_key_set": settings["adk"]["api_key_set"],
            "auth_ready": settings["adk"]["auth_ready"],
        },
    }

    logger.info(
        "Orchestrator plan-only completed. status=%s",
        summary["status"],
    )

    return summary


def run_orchestrator_from_incident(
    incident: dict,
    settings: dict,
    use_llm: bool = False,
    use_rag: bool = False,
    use_api: bool = False,
    search_limit: int = 5,
) -> dict:
    """
    Run the full incident workflow using a normalized incident dictionary.

    Args:
        incident: Standardized incident from the ingestion layer.
        settings: Application settings from load_settings().
        use_llm: When True, future agent steps may use Gemini via ADK.
        use_rag: Enable vector RAG in future agent steps.
        use_api: Use API query embeddings when RAG is enabled.
        search_limit: Knowledge base search limit for future agent steps.

    Returns:
        Full workflow result with per-step outputs and incident report.
    """
    return run_incident_workflow(
        incident=incident,
        settings=settings,
        use_llm=use_llm,
        use_rag=use_rag,
        use_api=use_api,
        search_limit=search_limit,
    )


def ingest_incident_from_args(args) -> dict:
    """
    Ingest an incident from CLI args, JSON file, or stdin.

    Priority:
    1. --incident-file
    2. --incident-stdin
    3. --dag-id + --task-id + --error
    """
    if args.incident_file:
        return ingest_incident_from_file(args.incident_file)

    if args.incident_stdin:
        return ingest_incident_from_stdin()

    if args.dag_id and args.task_id and args.error:
        return ingest_incident_from_cli(
            dag_id=args.dag_id,
            task_id=args.task_id,
            error_message=args.error,
        )

    raise ValueError(
        "Incident input required. Provide --incident-file, --incident-stdin, "
        "or all of --dag-id, --task-id, and --error."
    )


def build_argument_parser() -> argparse.ArgumentParser:
    """Create the command-line argument parser."""
    parser = argparse.ArgumentParser(
        description="Airflow Incident Resolution Agent",
    )
    parser.add_argument(
        "--show-config",
        action="store_true",
        help="Print loaded configuration and exit",
    )
    parser.add_argument(
        "--init-knowledge-base",
        action="store_true",
        help="Create and seed the local SQLite knowledge base",
    )
    parser.add_argument(
        "--force-reseed",
        action="store_true",
        help="Clear and reload sample knowledge base data",
    )
    parser.add_argument(
        "--kb-stats",
        action="store_true",
        help="Show knowledge base table counts",
    )
    parser.add_argument(
        "--kb-search",
        help="Search knowledge base tables for matching records",
    )
    parser.add_argument(
        "--kb-limit",
        type=int,
        default=5,
        help="Maximum rows per table for --kb-search (default: 5)",
    )
    parser.add_argument(
        "--list-mappings",
        action="store_true",
        help="List DAG-to-runbook mappings",
    )
    parser.add_argument(
        "--lookup-mapping",
        action="store_true",
        help="Lookup mapping metadata for --dag-id",
    )
    parser.add_argument(
        "--mapping-stats",
        action="store_true",
        help="Show mapping summary statistics",
    )
    parser.add_argument(
        "--owner-team",
        help="Filter --list-mappings by owner team",
    )
    parser.add_argument(
        "--priority",
        help="Filter --list-mappings by priority (for example, P1)",
    )
    parser.add_argument(
        "--mapping-search",
        help="Search --list-mappings by dag_id, team, or runbook file",
    )
    parser.add_argument(
        "--dag-context",
        action="store_true",
        help="Retrieve DAG source context for --dag-id",
    )
    parser.add_argument(
        "--include-dag-source",
        action="store_true",
        help="Include full DAG Python source in --dag-context output",
    )
    parser.add_argument(
        "--context-lines",
        type=int,
        default=20,
        help="Lines of source around focused task for --dag-context (default: 20)",
    )
    parser.add_argument(
        "--lookup-runbook",
        action="store_true",
        help="Lookup runbook for --dag-id and exit",
    )
    parser.add_argument(
        "--include-runbook-content",
        action="store_true",
        help="Include full runbook Markdown in --lookup-runbook output",
    )
    parser.add_argument(
        "--run-dag-context-agent",
        action="store_true",
        help="Run DAG Context Agent for --dag-id (and optional --task-id)",
    )
    parser.add_argument(
        "--run-runbook-agent",
        action="store_true",
        help="Run Runbook Agent for --dag-id (and optional --task-id)",
    )
    parser.add_argument(
        "--run-knowledge-base-agent",
        action="store_true",
        help="Run Knowledge Base Agent for --error (and optional --dag-id, --task-id)",
    )
    parser.add_argument(
        "--run-root-cause-agent",
        action="store_true",
        help="Run Root Cause Agent for --dag-id, --task-id, and --error",
    )
    parser.add_argument(
        "--run-resolution-agent",
        action="store_true",
        help="Run Resolution Agent for --dag-id, --task-id, and --error",
    )
    parser.add_argument(
        "--chunk-documents",
        action="store_true",
        help="Chunk learning assets for RAG and save to data/chunks/",
    )
    parser.add_argument(
        "--chunk-source",
        default="all",
        choices=["all", "runbook", "dag", "knowledge_base"],
        help="Source type for --chunk-documents (default: all)",
    )
    parser.add_argument(
        "--chunk-stats",
        action="store_true",
        help="Show statistics for saved document chunks",
    )
    parser.add_argument(
        "--list-chunks",
        action="store_true",
        help="List saved document chunks (use --chunk-limit to cap output)",
    )
    parser.add_argument(
        "--chunk-limit",
        type=int,
        default=10,
        help="Maximum chunks to print for --list-chunks (default: 10)",
    )
    parser.add_argument(
        "--embed-documents",
        action="store_true",
        help="Generate embeddings for saved document chunks",
    )
    parser.add_argument(
        "--use-api-embeddings",
        action="store_true",
        help="Use Google GenAI embeddings for --embed-documents (requires API key)",
    )
    parser.add_argument(
        "--embedding-stats",
        action="store_true",
        help="Show statistics for saved document embeddings",
    )
    parser.add_argument(
        "--list-embeddings",
        action="store_true",
        help="List saved embedding records (use --embedding-limit to cap output)",
    )
    parser.add_argument(
        "--embedding-limit",
        type=int,
        default=5,
        help="Maximum embedding records to print for --list-embeddings (default: 5)",
    )
    parser.add_argument(
        "--build-vector-store",
        action="store_true",
        help="Load embeddings into the local SQLite vector store",
    )
    parser.add_argument(
        "--force-reload-vectors",
        action="store_true",
        help="Clear vector store before --build-vector-store",
    )
    parser.add_argument(
        "--vector-store-stats",
        action="store_true",
        help="Show statistics for the local vector store",
    )
    parser.add_argument(
        "--vector-search",
        help="Search the vector store with a natural-language query",
    )
    parser.add_argument(
        "--vector-source",
        choices=["runbook", "dag", "knowledge_base"],
        help="Optional source filter for --vector-search",
    )
    parser.add_argument(
        "--vector-limit",
        type=int,
        default=5,
        help="Maximum matches for --vector-search (default: 5)",
    )
    parser.add_argument(
        "--use-api-query-embedding",
        action="store_true",
        help="Use Google GenAI to embed --vector-search query (requires API key)",
    )
    parser.add_argument(
        "--retrieve-context",
        action="store_true",
        help="Run RAG retrieval for --dag-id, --task-id, and --error",
    )
    parser.add_argument(
        "--retrieval-source",
        choices=["runbook", "dag", "knowledge_base"],
        help="Optional source filter for --retrieve-context",
    )
    parser.add_argument(
        "--retrieval-limit",
        type=int,
        default=5,
        help="Maximum matches for --retrieve-context (default: 5)",
    )
    parser.add_argument(
        "--use-llm",
        action="store_true",
        help="Use Gemini via ADK for specialist agents (requires API key)",
    )
    parser.add_argument(
        "--use-rag",
        action="store_true",
        help="Enable vector RAG retrieval in KB, Root Cause, and Resolution agents",
    )
    parser.add_argument(
        "--run-workflow",
        action="store_true",
        help="Execute the full orchestrator workflow (default when incident input is provided)",
    )
    parser.add_argument(
        "--plan-only",
        action="store_true",
        help="Build workflow plan only without executing steps (Step 1 learning mode)",
    )
    parser.add_argument(
        "--ingest-incident",
        action="store_true",
        help="Ingest and print normalized incident payload",
    )
    parser.add_argument(
        "--incident-file",
        help="Path to JSON incident payload file",
    )
    parser.add_argument(
        "--incident-stdin",
        action="store_true",
        help="Read JSON incident payload from stdin",
    )
    parser.add_argument(
        "--dag-id",
        help="Airflow DAG ID from the failed run",
    )
    parser.add_argument(
        "--task-id",
        help="Failed task ID inside the DAG",
    )
    parser.add_argument(
        "--error",
        help="Error message extracted from Airflow logs",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Print JSON output with indentation",
    )
    parser.add_argument(
        "--run-tests",
        action="store_true",
        help="Run the pytest test suite and exit with test status code",
    )
    parser.add_argument(
        "--run-evaluation",
        action="store_true",
        help="Run evaluation cases and score workflow outputs against expected results",
    )
    parser.add_argument(
        "--evaluation-cases-file",
        help="Path to JSON evaluation cases file (default: data/samples/evaluation_cases.json)",
    )
    return parser


def print_json(data: dict, pretty: bool) -> None:
    """Print a dictionary as JSON to stdout."""
    if pretty:
        print(json.dumps(data, indent=2))
    else:
        print(json.dumps(data))


def main() -> int:
    """Parse CLI arguments, load config, configure logging, and run."""
    parser = build_argument_parser()
    args = parser.parse_args()

    try:
        settings = load_settings()
    except ValueError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 1

    configure_logging(settings)
    logger = get_logger("main")

    logger.info(
        "Application started. env=%s log_level=%s",
        settings["app_env"],
        settings["log_level"],
    )

    if args.show_config:
        logger.info("Showing configuration and exiting.")
        print_json(settings, args.pretty)
        return 0

    if args.run_tests:
        import pytest

        logger.info("Running pytest test suite.")
        exit_code = pytest.main(["tests", "-v", "--tb=short"])
        return int(exit_code)

    if args.run_evaluation:
        try:
            result = run_evaluation_suite(
                settings=settings,
                cases_path=args.evaluation_cases_file,
                use_rag=args.use_rag,
                use_api=args.use_api_query_embedding,
                search_limit=args.kb_limit,
            )
        except (ValueError, FileNotFoundError) as error:
            logger.error("Evaluation suite failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0 if result["summary"]["all_passed"] else 1

    if args.init_knowledge_base:
        try:
            result = initialize_knowledge_base(
                settings,
                force_reseed=args.force_reseed,
            )
        except Exception as error:
            logger.error("Knowledge base initialization failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.kb_stats:
        try:
            result = get_knowledge_base_stats(settings)
        except Exception as error:
            logger.error("Knowledge base stats failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.kb_search:
        try:
            result = search_knowledge_base(
                settings,
                query_text=args.kb_search,
                limit=args.kb_limit,
            )
        except ValueError as error:
            logger.error("Knowledge base search failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except Exception as error:
            logger.error("Knowledge base search failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.chunk_documents:
        try:
            result = chunk_all_documents(
                settings=settings,
                source_type=args.chunk_source,
            )
        except ValueError as error:
            logger.error("Document chunking failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except FileNotFoundError as error:
            logger.error("Document chunking failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.chunk_stats:
        try:
            chunk_result = load_document_chunks(settings)
            result = get_document_chunk_stats(chunk_result)
        except FileNotFoundError as error:
            logger.error("Chunk stats failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.list_chunks:
        try:
            chunk_result = load_document_chunks(settings)
            chunks = chunk_result.get("chunks", [])
            preview_chunks = chunks[: args.chunk_limit]
            result = {
                "chunk_count": chunk_result.get("chunk_count", 0),
                "preview_count": len(preview_chunks),
                "chunks": preview_chunks,
                "status": "ok",
            }
        except FileNotFoundError as error:
            logger.error("List chunks failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.embed_documents:
        try:
            result = embed_all_chunks(
                settings=settings,
                use_api=args.use_api_embeddings,
            )
        except ValueError as error:
            logger.error("Document embedding failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except FileNotFoundError as error:
            logger.error("Document embedding failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.embedding_stats:
        try:
            embedding_result = load_document_embeddings(settings)
            result = get_document_embedding_stats(embedding_result)
        except FileNotFoundError as error:
            logger.error("Embedding stats failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.list_embeddings:
        try:
            embedding_result = load_document_embeddings(settings)
            records = embedding_result.get("records", [])
            preview_records = []
            for record in records[: args.embedding_limit]:
                preview_record = dict(record)
                embedding_vector = preview_record.get("embedding", [])
                preview_record["embedding_preview"] = embedding_vector[:5]
                preview_record.pop("embedding", None)
                preview_records.append(preview_record)

            result = {
                "embedded_count": embedding_result.get("embedded_count", 0),
                "preview_count": len(preview_records),
                "records": preview_records,
                "status": "ok",
            }
        except FileNotFoundError as error:
            logger.error("List embeddings failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.build_vector_store:
        try:
            result = build_vector_store(
                settings=settings,
                force_reload=args.force_reload_vectors,
            )
        except ValueError as error:
            logger.error("Vector store build failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except FileNotFoundError as error:
            logger.error("Vector store build failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.vector_store_stats:
        try:
            result = get_vector_store_stats(settings)
        except Exception as error:
            logger.error("Vector store stats failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.vector_search:
        try:
            result = search_vector_store(
                settings=settings,
                query_text=args.vector_search,
                limit=args.vector_limit,
                source_type=args.vector_source or "",
                use_api=args.use_api_query_embedding,
            )
        except ValueError as error:
            logger.error("Vector search failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except FileNotFoundError as error:
            logger.error("Vector search failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.retrieve_context:
        if not args.dag_id:
            logger.error("Missing required argument for retrieval: --dag-id")
            print("Error: --retrieve-context requires --dag-id.", file=sys.stderr)
            return 1
        if not args.task_id:
            logger.error("Missing required argument for retrieval: --task-id")
            print("Error: --retrieve-context requires --task-id.", file=sys.stderr)
            return 1
        if not args.error:
            logger.error("Missing required argument for retrieval: --error")
            print("Error: --retrieve-context requires --error.", file=sys.stderr)
            return 1

        try:
            result = retrieve_context(
                settings=settings,
                error_message=args.error,
                dag_id=args.dag_id,
                task_id=args.task_id,
                source_type=args.retrieval_source or "",
                limit=args.retrieval_limit,
                use_api=args.use_api_query_embedding,
            )
        except ValueError as error:
            logger.error("Retrieval pipeline failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except FileNotFoundError as error:
            logger.error("Retrieval pipeline failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.list_mappings:
        try:
            result = list_dag_mappings(
                settings,
                owner_team=args.owner_team or "",
                priority=args.priority or "",
                search_query=args.mapping_search or "",
            )
        except ValueError as error:
            logger.error("Mapping list failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except FileNotFoundError as error:
            logger.error("Mapping list failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.mapping_stats:
        try:
            result = get_dag_mapping_stats(settings)
        except FileNotFoundError as error:
            logger.error("Mapping stats failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.lookup_mapping:
        if not args.dag_id:
            logger.error("Missing required argument for mapping lookup: --dag-id")
            print("Error: --lookup-mapping requires --dag-id.", file=sys.stderr)
            return 1

        try:
            result = lookup_mapping_by_dag_id(settings, dag_id=args.dag_id)
        except ValueError as error:
            logger.error("Mapping lookup failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except FileNotFoundError as error:
            logger.error("Mapping lookup failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.dag_context:
        if not args.dag_id:
            logger.error("Missing required argument for DAG context: --dag-id")
            print("Error: --dag-context requires --dag-id.", file=sys.stderr)
            return 1

        try:
            result = retrieve_dag_context(
                settings,
                dag_id=args.dag_id,
                task_id=args.task_id or "",
                include_full_source=args.include_dag_source,
                context_lines=args.context_lines,
            )
        except ValueError as error:
            logger.error("DAG context retrieval failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except FileNotFoundError as error:
            logger.error("DAG context retrieval failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.lookup_runbook:
        if not args.dag_id:
            logger.error("Missing required argument for runbook lookup: --dag-id")
            print("Error: --lookup-runbook requires --dag-id.", file=sys.stderr)
            return 1

        try:
            result = lookup_runbook_by_dag_id(
                settings,
                dag_id=args.dag_id,
                include_full_content=args.include_runbook_content,
            )
        except ValueError as error:
            logger.error("Runbook lookup failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except FileNotFoundError as error:
            logger.error("Runbook lookup failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.run_knowledge_base_agent:
        if not args.error:
            logger.error("Missing required argument for Knowledge Base Agent: --error")
            print("Error: --run-knowledge-base-agent requires --error.", file=sys.stderr)
            return 1

        try:
            result = run_knowledge_base_agent(
                error_message=args.error,
                dag_id=args.dag_id or "",
                task_id=args.task_id or "",
                settings=settings,
                use_llm=args.use_llm,
                search_limit=args.kb_limit,
                use_rag=args.use_rag,
                use_api=args.use_api_query_embedding,
            )
        except ValueError as error:
            logger.error("Knowledge Base Agent failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except FileNotFoundError as error:
            logger.error("Knowledge Base Agent failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.run_root_cause_agent:
        if not args.dag_id:
            logger.error("Missing required argument for Root Cause Agent: --dag-id")
            print("Error: --run-root-cause-agent requires --dag-id.", file=sys.stderr)
            return 1
        if not args.task_id:
            logger.error("Missing required argument for Root Cause Agent: --task-id")
            print("Error: --run-root-cause-agent requires --task-id.", file=sys.stderr)
            return 1
        if not args.error:
            logger.error("Missing required argument for Root Cause Agent: --error")
            print("Error: --run-root-cause-agent requires --error.", file=sys.stderr)
            return 1

        try:
            result = run_root_cause_agent(
                dag_id=args.dag_id,
                task_id=args.task_id,
                error_message=args.error,
                settings=settings,
                use_llm=args.use_llm,
                search_limit=args.kb_limit,
                use_rag=args.use_rag,
                use_api=args.use_api_query_embedding,
            )
        except ValueError as error:
            logger.error("Root Cause Agent failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except FileNotFoundError as error:
            logger.error("Root Cause Agent failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.run_resolution_agent:
        if not args.dag_id:
            logger.error("Missing required argument for Resolution Agent: --dag-id")
            print("Error: --run-resolution-agent requires --dag-id.", file=sys.stderr)
            return 1
        if not args.task_id:
            logger.error("Missing required argument for Resolution Agent: --task-id")
            print("Error: --run-resolution-agent requires --task-id.", file=sys.stderr)
            return 1
        if not args.error:
            logger.error("Missing required argument for Resolution Agent: --error")
            print("Error: --run-resolution-agent requires --error.", file=sys.stderr)
            return 1

        try:
            result = run_resolution_agent(
                dag_id=args.dag_id,
                task_id=args.task_id,
                error_message=args.error,
                settings=settings,
                use_llm=args.use_llm,
                search_limit=args.kb_limit,
                use_rag=args.use_rag,
                use_api=args.use_api_query_embedding,
            )
        except ValueError as error:
            logger.error("Resolution Agent failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except FileNotFoundError as error:
            logger.error("Resolution Agent failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.run_runbook_agent:
        if not args.dag_id:
            logger.error("Missing required argument for Runbook Agent: --dag-id")
            print("Error: --run-runbook-agent requires --dag-id.", file=sys.stderr)
            return 1

        try:
            result = run_runbook_agent(
                dag_id=args.dag_id,
                task_id=args.task_id or "",
                settings=settings,
                use_llm=args.use_llm,
            )
        except ValueError as error:
            logger.error("Runbook Agent failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except FileNotFoundError as error:
            logger.error("Runbook Agent failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.run_dag_context_agent:
        if not args.dag_id:
            logger.error("Missing required argument for DAG Context Agent: --dag-id")
            print("Error: --run-dag-context-agent requires --dag-id.", file=sys.stderr)
            return 1

        try:
            result = run_dag_context_agent(
                dag_id=args.dag_id,
                task_id=args.task_id or "",
                settings=settings,
                use_llm=args.use_llm,
            )
        except ValueError as error:
            logger.error("DAG Context Agent failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except FileNotFoundError as error:
            logger.error("DAG Context Agent failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(result, args.pretty)
        return 0

    if args.ingest_incident:
        try:
            incident = ingest_incident_from_args(args)
        except ValueError as error:
            logger.error("Incident ingestion failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except FileNotFoundError as error:
            logger.error("Incident ingestion failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print_json(incident, args.pretty)
        return 0

    try:
        incident = ingest_incident_from_args(args)
    except ValueError as error:
        logger.error("Orchestrator failed during ingestion: %s", error)
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except FileNotFoundError as error:
        logger.error("Orchestrator failed during ingestion: %s", error)
        print(f"Error: {error}", file=sys.stderr)
        return 1

    if args.plan_only:
        try:
            summary = run_orchestrator_plan_only(incident, settings)
        except ValueError as error:
            logger.error("Orchestrator plan-only failed: %s", error)
            print(f"Error: {error}", file=sys.stderr)
            return 1
        print_json(summary, args.pretty)
        return 0

    try:
        summary = run_orchestrator_from_incident(
            incident=incident,
            settings=settings,
            use_llm=args.use_llm,
            use_rag=args.use_rag,
            use_api=args.use_api_query_embedding,
            search_limit=args.kb_limit,
        )
    except ValueError as error:
        logger.error("Orchestrator workflow failed: %s", error)
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except FileNotFoundError as error:
        logger.error("Orchestrator workflow failed: %s", error)
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print_json(summary, args.pretty)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
