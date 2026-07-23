from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from codebase_analyzer.chunker import chunk_source_files
from codebase_analyzer.config import AnalyzerConfig
from codebase_analyzer.loader import load_readme_excerpt, load_source_files
from codebase_analyzer.offline_builder import build_offline_knowledge, write_knowledge
from codebase_analyzer.static_metrics import compute_static_metrics


def _ensure_src_on_path() -> None:
    src = Path(__file__).resolve().parent.parent
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))


def _apply_cli_overrides(
    config: AnalyzerConfig,
    output: Path | None,
    max_chunks: int | None,
) -> AnalyzerConfig:
    return AnalyzerConfig(
        codebase_root=config.codebase_root,
        output_path=output or config.output_path,
        include_extensions=config.include_extensions,
        exclude_dir_names=config.exclude_dir_names,
        include_tests=config.include_tests,
        max_tokens_per_chunk=config.max_tokens_per_chunk,
        chunk_overlap_tokens=config.chunk_overlap_tokens,
        model_name=config.model_name,
        max_chunk_llm_calls=max_chunks if max_chunks is not None else config.max_chunk_llm_calls,
    )


def run_analysis(config: AnalyzerConfig, offline: bool) -> Path:
    files = load_source_files(config)
    if not files:
        raise RuntimeError(f"No source files found under {config.codebase_root}")

    static_metrics = compute_static_metrics(files)
    chunks = chunk_source_files(
        files,
        config.model_name,
        config.max_tokens_per_chunk,
        config.chunk_overlap_tokens,
    )
    if config.max_chunk_llm_calls:
        chunks = chunks[: config.max_chunk_llm_calls]

    readme = load_readme_excerpt(config)
    codebase_path = str(config.codebase_root.resolve())

    if offline or not os.getenv("OPENAI_API_KEY"):
        knowledge = build_offline_knowledge(
            readme_excerpt=readme,
            static_metrics=static_metrics,
            codebase_path=codebase_path,
            model_label="offline-static" if offline else "offline-static (no API key)",
            chunks_processed=len(chunks),
            token_budget=config.max_tokens_per_chunk,
        )
        write_knowledge(str(config.output_path), knowledge)
        return config.output_path

    from codebase_analyzer.llm_analyzer import LlmAnalyzer

    analyzer = LlmAnalyzer(config.model_name)
    chunk_results = [analyzer.analyze_chunk(c) for c in chunks]
    from datetime import datetime, timezone

    knowledge = analyzer.synthesize(
        readme_excerpt=readme,
        static_metrics=static_metrics,
        chunk_results=chunk_results,
        metadata_overrides={
            "analyzed_at": datetime.now(timezone.utc).isoformat(),
            "codebase_path": codebase_path,
            "llm_model": config.model_name,
            "chunks_processed": len(chunks),
            "token_budget_per_chunk": config.max_tokens_per_chunk,
        },
    )
    write_knowledge(str(config.output_path), knowledge)
    return config.output_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Extract structured knowledge from spring-rest-sakila using an LLM."
    )
    parser.add_argument(
        "--codebase-root",
        type=Path,
        default=None,
        help="Path to spring-rest-sakila root (default: repo root)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output JSON path (default: codebase-analyzer/output/knowledge.json)",
    )
    parser.add_argument(
        "--max-chunks",
        type=int,
        default=None,
        help="Limit number of chunks sent to LLM (for cost control)",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Skip LLM calls; emit JSON from static analysis and README only",
    )
    return parser


def main() -> int:
    _ensure_src_on_path()
    env_path = Path(__file__).resolve().parents[2] / ".env"
    load_dotenv(env_path)

    args = build_parser().parse_args()
    base_config = AnalyzerConfig.from_env(args.codebase_root)
    config = _apply_cli_overrides(base_config, args.output, args.max_chunks)

    out = run_analysis(config, offline=args.offline)
    print(f"Wrote structured knowledge to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
