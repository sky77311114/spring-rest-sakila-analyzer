from __future__ import annotations

import re
from dataclasses import dataclass

import tiktoken

from codebase_analyzer.loader import SourceFile


@dataclass(frozen=True)
class CodeChunk:
    chunk_id: int
    file_paths: list[str]
    text: str
    estimated_tokens: int


def get_encoding(model_name: str) -> tiktoken.Encoding:
    try:
        return tiktoken.encoding_for_model(model_name)
    except KeyError:
        return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str, encoding: tiktoken.Encoding) -> int:
    return len(encoding.encode(text))


def chunk_source_files(
    files: list[SourceFile],
    model_name: str,
    max_tokens: int,
    overlap_tokens: int,
) -> list[CodeChunk]:
    encoding = get_encoding(model_name)
    chunks: list[CodeChunk] = []
    chunk_id = 0
    current_paths: list[str] = []
    current_parts: list[str] = []
    current_tokens = 0

    def flush() -> None:
        nonlocal chunk_id, current_paths, current_parts, current_tokens
        if not current_parts:
            return
        body = "\n\n".join(current_parts)
        chunks.append(
            CodeChunk(
                chunk_id=chunk_id,
                file_paths=list(current_paths),
                text=body,
                estimated_tokens=count_tokens(body, encoding),
            )
        )
        chunk_id += 1
        if overlap_tokens > 0 and current_parts:
            overlap_text = body[-overlap_tokens * 4 :]
            current_parts = [overlap_text]
            current_paths = current_paths[-3:]
            current_tokens = count_tokens(overlap_text, encoding)
        else:
            current_parts = []
            current_paths = []
            current_tokens = 0

    for sf in files:
        header = f"--- FILE: {sf.relative_path} ---\n"
        block = header + sf.content
        block_tokens = count_tokens(block, encoding)

        if block_tokens > max_tokens:
            flush()
            sub_chunks = _split_large_file(sf, encoding, max_tokens)
            for sub in sub_chunks:
                chunks.append(
                    CodeChunk(
                        chunk_id=chunk_id,
                        file_paths=[sf.relative_path],
                        text=sub,
                        estimated_tokens=count_tokens(sub, encoding),
                    )
                )
                chunk_id += 1
            continue

        if current_tokens + block_tokens > max_tokens and current_parts:
            flush()

        current_parts.append(block)
        current_paths.append(sf.relative_path)
        current_tokens += block_tokens

    flush()
    return chunks


def _split_large_file(
    sf: SourceFile, encoding: tiktoken.Encoding, max_tokens: int
) -> list[str]:
    lines = sf.content.splitlines()
    parts: list[str] = []
    buf: list[str] = [f"--- FILE: {sf.relative_path} (part) ---"]
    buf_tokens = count_tokens(buf[0], encoding)

    for line in lines:
        line_tokens = count_tokens(line + "\n", encoding)
        if buf_tokens + line_tokens > max_tokens and len(buf) > 1:
            parts.append("\n".join(buf))
            buf = [f"--- FILE: {sf.relative_path} (part) ---", line]
            buf_tokens = count_tokens("\n".join(buf), encoding)
        else:
            buf.append(line)
            buf_tokens += line_tokens

    if len(buf) > 1:
        parts.append("\n".join(buf))
    return parts or [f"--- FILE: {sf.relative_path} ---\n{sf.content[: max_tokens * 4]}"]
