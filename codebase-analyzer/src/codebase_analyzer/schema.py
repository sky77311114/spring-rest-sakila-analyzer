from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


class MethodInsight(BaseModel):
    name: str
    signature: str
    description: str
    http_mapping: str | None = None
    security_notes: str | None = None


class ClassInsight(BaseModel):
    file_path: str
    class_name: str
    kind: str = Field(
        description="e.g. controller, service, repository, entity, config, other"
    )
    summary: str
    methods: list[MethodInsight] = Field(default_factory=list)


class ModuleInsight(BaseModel):
    name: str
    description: str
    key_packages: list[str] = Field(default_factory=list)


class ApiEndpointInsight(BaseModel):
    path: str
    methods: list[str]
    controller: str
    description: str


class ComplexityInsight(BaseModel):
    total_files_analyzed: int
    total_lines_of_code: int
    java_source_files: int
    approximate_public_methods: int
    cyclomatic_complexity_notes: str
    noteworthy_aspects: list[str] = Field(default_factory=list)


class ProjectOverview(BaseModel):
    name: str
    purpose: str
    functionality_summary: str
    tech_stack: list[str] = Field(default_factory=list)
    architecture_pattern: str


class AnalysisMetadata(BaseModel):
    analyzed_at: str
    codebase_path: str
    llm_model: str
    chunks_processed: int
    token_budget_per_chunk: int


class CodebaseKnowledge(BaseModel):
    project: ProjectOverview
    modules: list[ModuleInsight] = Field(default_factory=list)
    api_endpoints: list[ApiEndpointInsight] = Field(default_factory=list)
    classes_and_methods: list[ClassInsight] = Field(default_factory=list)
    complexity: ComplexityInsight
    metadata: AnalysisMetadata

    @classmethod
    def empty_shell(cls, codebase_path: str, model: str, token_budget: int) -> CodebaseKnowledge:
        now = datetime.now(timezone.utc).isoformat()
        return cls(
            project=ProjectOverview(
                name="spring-rest-sakila",
                purpose="",
                functionality_summary="",
                tech_stack=[],
                architecture_pattern="",
            ),
            complexity=ComplexityInsight(
                total_files_analyzed=0,
                total_lines_of_code=0,
                java_source_files=0,
                approximate_public_methods=0,
                cyclomatic_complexity_notes="",
            ),
            metadata=AnalysisMetadata(
                analyzed_at=now,
                codebase_path=codebase_path,
                llm_model=model,
                chunks_processed=0,
                token_budget_per_chunk=token_budget,
            ),
        )


class ChunkExtraction(BaseModel):
    """Partial structured insights from one code chunk."""

    classes: list[ClassInsight] = Field(default_factory=list)
    api_endpoints: list[ApiEndpointInsight] = Field(default_factory=list)
    module_hints: list[str] = Field(default_factory=list)
    noteworthy_aspects: list[str] = Field(default_factory=list)
    tech_stack_hints: list[str] = Field(default_factory=list)


class SynthesisInput(BaseModel):
    """Payload for final merge prompt."""

    static_metrics: dict[str, Any]
    chunk_summaries: list[dict[str, Any]]
    readme_excerpt: str
