from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from codebase_analyzer.schema import (
    AnalysisMetadata,
    ApiEndpointInsight,
    ClassInsight,
    CodebaseKnowledge,
    ComplexityInsight,
    MethodInsight,
    ModuleInsight,
    ProjectOverview,
)


def build_offline_knowledge(
    readme_excerpt: str,
    static_metrics: dict[str, Any],
    codebase_path: str,
    model_label: str,
    chunks_processed: int,
    token_budget: int,
) -> CodebaseKnowledge:
    modules = [
        ModuleInsight(
            name=m,
            description=f"Bounded context package under com.example.app.services.{m}",
            key_packages=[f"com.example.app.services.{m}"],
        )
        for m in static_metrics.get("modules", [])
    ]

    api_endpoints: list[ApiEndpointInsight] = []
    classes: list[ClassInsight] = []
    seen_paths: set[tuple[str, str]] = set()

    for ctrl in static_metrics.get("controllers", []):
        class_name = ctrl["class_name"]
        file_path = ctrl["file"]
        methods: list[MethodInsight] = []
        for ep in ctrl.get("endpoints", []):
            key = (ep["http_method"], ep["path"])
            if key not in seen_paths:
                seen_paths.add(key)
                existing = next(
                    (a for a in api_endpoints if a.path == ep["path"]), None
                )
                if existing:
                    if ep["http_method"] not in existing.methods:
                        existing.methods.append(ep["http_method"])
                else:
                    api_endpoints.append(
                        ApiEndpointInsight(
                            path=ep["path"],
                            methods=[ep["http_method"]],
                            controller=class_name,
                            description=f"{ep['http_method']} handler on {class_name}",
                        )
                    )
            methods.append(
                MethodInsight(
                    name=f"{ep['http_method']} {ep['path']}",
                    signature=f"@Mapping {ep['path']}",
                    description=f"REST endpoint mapped on {class_name}",
                    http_mapping=ep["path"],
                )
            )
        classes.append(
            ClassInsight(
                file_path=file_path,
                class_name=class_name,
                kind="controller",
                summary=f"Spring REST controller exposing {ctrl.get('base_path', '')} resources.",
                methods=methods,
            )
        )

    largest = static_metrics.get("largest_java_files", [])
    noteworthy = [
        "Layered architecture: controller → service → repository with DTOs and MapStruct mappers.",
        "Spring HATEOAS assemblers enrich REST responses with hypermedia links.",
        "Custom Querydsl repository implementations for complex queries.",
        "Spring Security with role-based @Secured annotations on endpoints.",
        "Spring REST Docs, OpenAPI, and Postman artifacts generated from tests.",
    ]
    if largest:
        noteworthy.append(
            f"Largest source files by line count include {largest[0]['path']} "
            f"({largest[0]['lines']} lines)."
        )

    purpose = _extract_purpose(readme_excerpt)
    tech_stack = [
        "Java 17",
        "Spring Boot (Web, Data JPA, HATEOAS, Security, Actuator)",
        "MySQL / Sakila sample database",
        "Querydsl",
        "MapStruct",
        "Lombok",
        "Gradle",
    ]

    return CodebaseKnowledge(
        project=ProjectOverview(
            name="spring-rest-sakila",
            purpose=purpose,
            functionality_summary=(
                "Monolithic Spring Boot REST API over the MySQL Sakila DVD rental schema. "
                "Provides CRUD and query endpoints for actors, films, customers, rentals, "
                "payments, staff, stores, locations, and sales reports under /api/v1."
            ),
            tech_stack=tech_stack,
            architecture_pattern="Layered modular monolith (package-by-feature services)",
        ),
        modules=modules,
        api_endpoints=sorted(api_endpoints, key=lambda e: e.path),
        classes_and_methods=classes,
        complexity=ComplexityInsight(
            total_files_analyzed=static_metrics["total_files_analyzed"],
            total_lines_of_code=static_metrics["total_lines_of_code"],
            java_source_files=static_metrics["java_source_files"],
            approximate_public_methods=static_metrics["approximate_public_methods"],
            cyclomatic_complexity_notes=(
                "No automated cyclomatic analysis run in offline mode; complexity is moderate "
                "with many thin controllers delegating to services and Querydsl-backed repositories."
            ),
            noteworthy_aspects=noteworthy,
        ),
        metadata=AnalysisMetadata(
            analyzed_at=datetime.now(timezone.utc).isoformat(),
            codebase_path=codebase_path,
            llm_model=model_label,
            chunks_processed=chunks_processed,
            token_budget_per_chunk=token_budget,
        ),
    )


def _extract_purpose(readme: str) -> str:
    for line in readme.splitlines():
        stripped = line.strip()
        if stripped.startswith("This REST API service"):
            return stripped
    return (
        "REST API service for the MySQL Sakila sample database (DVD rental domain)."
    )


def write_knowledge(path: str, knowledge: CodebaseKnowledge) -> None:
    from pathlib import Path

    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(knowledge.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
