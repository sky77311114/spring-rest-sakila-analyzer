from __future__ import annotations

import json
import os
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import ValidationError

from codebase_analyzer.chunker import CodeChunk
from codebase_analyzer.schema import ChunkExtraction, CodebaseKnowledge


CHUNK_SYSTEM = """You are a senior software architect analyzing a Spring Boot Java codebase.
Extract structured facts only from the provided source files. Do not invent classes or endpoints.
For each class you identify, list public/protected methods with accurate signatures copied from the code.
For REST controllers, include HTTP mapping hints when visible from annotations.
Keep descriptions concise and factual."""


CHUNK_USER = """Analyze this code chunk and return JSON matching the schema.

Chunk id: {chunk_id}
Files in chunk: {file_paths}

<source>
{code}
</source>"""


SYNTHESIS_SYSTEM = """You produce a final consolidated JSON knowledge base about a Java Spring Boot project.
Merge chunk extractions and static metrics into one coherent document.
Resolve duplicates, prefer the most complete method signatures, and write a clear project overview.
Technology stack should reflect dependencies visible in Gradle/build files and README when provided."""


SYNTHESIS_USER = """Create the final codebase knowledge JSON.

README excerpt:
{readme}

Static metrics (JSON):
{static_metrics}

Aggregated chunk extractions (JSON):
{chunk_data}

Requirements:
- project.purpose and functionality_summary should explain Sakila REST API scope
- modules: one entry per bounded context (catalog, customer, store, etc.)
- api_endpoints: deduplicated list with path, HTTP methods, controller, description
- classes_and_methods: focus on controllers, services, and repositories; include key methods
- complexity: use static metrics and add noteworthy_aspects (Querydsl, HATEOAS, security, etc.)
"""


class LlmAnalyzer:
    def __init__(self, model_name: str, temperature: float = 0.1) -> None:
        if not os.getenv("OPENAI_API_KEY"):
            raise RuntimeError(
                "OPENAI_API_KEY is not set. Copy codebase-analyzer/.env.example to .env "
                "or export the variable before running."
            )
        self.model_name = model_name
        self.llm = ChatOpenAI(model=model_name, temperature=temperature)
        self.chunk_llm = self.llm.with_structured_output(ChunkExtraction)
        self.final_llm = self.llm.with_structured_output(CodebaseKnowledge)

    def analyze_chunk(self, chunk: CodeChunk) -> ChunkExtraction:
        prompt = CHUNK_USER.format(
            chunk_id=chunk.chunk_id,
            file_paths=", ".join(chunk.file_paths),
            code=chunk.text,
        )
        try:
            result = self.chunk_llm.invoke(
                [
                    SystemMessage(content=CHUNK_SYSTEM),
                    HumanMessage(content=prompt),
                ]
            )
            if isinstance(result, ChunkExtraction):
                return result
            return ChunkExtraction.model_validate(result)
        except (ValidationError, ValueError, TypeError) as exc:
            return ChunkExtraction(
                noteworthy_aspects=[f"chunk {chunk.chunk_id} parse issue: {exc}"]
            )

    def synthesize(
        self,
        readme_excerpt: str,
        static_metrics: dict[str, Any],
        chunk_results: list[ChunkExtraction],
        metadata_overrides: dict[str, Any],
    ) -> CodebaseKnowledge:
        chunk_data = [c.model_dump() for c in chunk_results]
        prompt = SYNTHESIS_USER.format(
            readme=readme_excerpt,
            static_metrics=json.dumps(static_metrics, indent=2),
            chunk_data=json.dumps(chunk_data, indent=2)[:120_000],
        )
        result = self.final_llm.invoke(
            [
                SystemMessage(content=SYNTHESIS_SYSTEM),
                HumanMessage(content=prompt),
            ]
        )
        if isinstance(result, CodebaseKnowledge):
            knowledge = result
        else:
            knowledge = CodebaseKnowledge.model_validate(result)

        knowledge.metadata.analyzed_at = metadata_overrides["analyzed_at"]
        knowledge.metadata.codebase_path = metadata_overrides["codebase_path"]
        knowledge.metadata.llm_model = metadata_overrides["llm_model"]
        knowledge.metadata.chunks_processed = metadata_overrides["chunks_processed"]
        knowledge.metadata.token_budget_per_chunk = metadata_overrides[
            "token_budget_per_chunk"
        ]
        return knowledge
