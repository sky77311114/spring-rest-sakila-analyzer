from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


DEFAULT_INCLUDE_EXTENSIONS = {".java", ".yaml", ".yml", ".kts", ".properties", ".xml"}
DEFAULT_EXCLUDE_DIRS = {
    ".git",
    ".gradle",
    "build",
    "out",
    "node_modules",
    "__pycache__",
    ".idea",
    "codebase-analyzer",
}


@dataclass(frozen=True)
class AnalyzerConfig:
    codebase_root: Path
    output_path: Path
    include_extensions: frozenset[str]
    exclude_dir_names: frozenset[str]
    include_tests: bool
    max_tokens_per_chunk: int
    chunk_overlap_tokens: int
    model_name: str
    max_chunk_llm_calls: int | None

    @classmethod
    def from_env(cls, codebase_root: Path | None = None) -> AnalyzerConfig:
        root = codebase_root or Path(__file__).resolve().parents[3]
        output = Path(
            os.getenv(
                "ANALYZER_OUTPUT",
                str(root / "codebase-analyzer" / "output" / "knowledge.json"),
            )
        )
        return cls(
            codebase_root=root,
            output_path=output,
            include_extensions=frozenset(DEFAULT_INCLUDE_EXTENSIONS),
            exclude_dir_names=frozenset(DEFAULT_EXCLUDE_DIRS),
            include_tests=os.getenv("ANALYZER_INCLUDE_TESTS", "false").lower()
            == "true",
            max_tokens_per_chunk=int(os.getenv("ANALYZER_MAX_TOKENS_PER_CHUNK", "12000")),
            chunk_overlap_tokens=int(os.getenv("ANALYZER_CHUNK_OVERLAP", "200")),
            model_name=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            max_chunk_llm_calls=(
                int(os.getenv("ANALYZER_MAX_CHUNKS", "0")) or None
            ),
        )
