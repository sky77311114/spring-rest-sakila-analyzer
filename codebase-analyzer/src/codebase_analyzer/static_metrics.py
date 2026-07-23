from __future__ import annotations

import re
from typing import Any

from codebase_analyzer.loader import SourceFile

JAVA_CLASS = re.compile(r"(?m)^(?:public\s+)?(?:abstract\s+)?(?:class|interface|enum)\s+(\w+)")
REST_MAPPING = re.compile(r'@RequestMapping\s*\(\s*(?:value\s*=\s*)?"([^"]+)"')
GET_MAPPING = re.compile(r'@GetMapping\s*\(\s*(?:path\s*=\s*)?"([^"]*)"')
POST_MAPPING = re.compile(r'@PostMapping\s*\(\s*(?:path\s*=\s*)?"([^"]*)"')
PUT_MAPPING = re.compile(r'@PutMapping\s*\(\s*(?:path\s*=\s*)?"([^"]*)"')
DELETE_MAPPING = re.compile(r'@DeleteMapping\s*\(\s*(?:path\s*=\s*)?"([^"]*)"')
REST_CONTROLLER = re.compile(r"@RestController")


def compute_static_metrics(files: list[SourceFile]) -> dict[str, Any]:
    java_files = [f for f in files if f.extension == ".java"]
    total_loc = sum(f.line_count for f in files)
    public_methods = 0
    controllers: list[dict[str, Any]] = []

    for sf in java_files:
        public_methods += len(
            re.findall(r"(?m)^\s*public\s+(?!class|interface|enum)", sf.content)
        )
        if REST_CONTROLLER.search(sf.content):
            class_match = JAVA_CLASS.search(sf.content)
            class_name = class_match.group(1) if class_match else sf.relative_path
            base = REST_MAPPING.search(sf.content)
            base_path = base.group(1) if base else ""
            endpoints = _extract_endpoint_stubs(sf.content, base_path, class_name)
            controllers.append(
                {
                    "file": sf.relative_path,
                    "class_name": class_name,
                    "base_path": base_path,
                    "endpoints": endpoints,
                }
            )

    modules = _infer_modules(java_files)
    large_files = sorted(java_files, key=lambda f: f.line_count, reverse=True)[:10]

    return {
        "total_files_analyzed": len(files),
        "total_lines_of_code": total_loc,
        "java_source_files": len(java_files),
        "approximate_public_methods": public_methods,
        "controllers": controllers,
        "modules": modules,
        "largest_java_files": [
            {"path": f.relative_path, "lines": f.line_count} for f in large_files
        ],
    }


def _extract_endpoint_stubs(
    content: str, base_path: str, class_name: str
) -> list[dict[str, str]]:
    stubs: list[dict[str, str]] = []
    patterns = [
        ("GET", GET_MAPPING),
        ("POST", POST_MAPPING),
        ("PUT", PUT_MAPPING),
        ("DELETE", DELETE_MAPPING),
    ]
    for http_method, pattern in patterns:
        for match in pattern.finditer(content):
            sub = match.group(1) or ""
            full = _join_paths(base_path, sub)
            stubs.append(
                {
                    "http_method": http_method,
                    "path": full,
                    "controller": class_name,
                }
            )
    return stubs


def _join_paths(base: str, sub: str) -> str:
    if not base:
        return sub or "/"
    if not sub:
        return base
    return f"{base.rstrip('/')}/{sub.lstrip('/')}"


def _infer_modules(java_files: list[SourceFile]) -> list[str]:
    modules: set[str] = set()
    for sf in java_files:
        if "/services/" in sf.relative_path.replace("\\", "/"):
            parts = sf.relative_path.replace("\\", "/").split("/")
            try:
                idx = parts.index("services")
                if idx + 1 < len(parts):
                    modules.add(parts[idx + 1])
            except ValueError:
                pass
    return sorted(modules)
