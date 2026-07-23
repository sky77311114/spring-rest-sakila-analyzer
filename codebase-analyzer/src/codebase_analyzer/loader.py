from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from codebase_analyzer.config import AnalyzerConfig


@dataclass(frozen=True)
class SourceFile:
    relative_path: str
    absolute_path: Path
    content: str
    line_count: int
    extension: str


def _should_skip_path(path: Path, config: AnalyzerConfig) -> bool:
    parts = set(path.parts)
    if parts & config.exclude_dir_names:
        return True
    if not config.include_tests and "test" in parts:
        return True
    if path.suffix.lower() not in config.include_extensions:
        return True
    return False


def load_source_files(config: AnalyzerConfig) -> list[SourceFile]:
    root = config.codebase_root.resolve()
    files: list[SourceFile] = []

    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        try:
            rel = path.relative_to(root)
        except ValueError:
            continue
        if _should_skip_path(rel, config):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        files.append(
            SourceFile(
                relative_path=rel.as_posix(),
                absolute_path=path,
                content=text,
                line_count=len(text.splitlines()),
                extension=path.suffix.lower(),
            )
        )
    return files


def load_readme_excerpt(config: AnalyzerConfig, max_chars: int = 4000) -> str:
    readme = config.codebase_root / "README.md"
    if not readme.is_file():
        return ""
    text = readme.read_text(encoding="utf-8", errors="replace")
    return text[:max_chars]
