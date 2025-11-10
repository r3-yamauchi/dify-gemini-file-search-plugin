# where: gemini_file_search/tools/search_tool.py
# what: Perform semantic search using Gemini File Search with RAG.
# why: Enable users to query indexed documents and get AI-generated answers with citations.

from __future__ import annotations

import logging
from typing import Any


from dify_plugin.entities.tool import ToolInvokeMessage

from . import _base

logger = logging.getLogger(__name__)


class SearchTool(_base.BaseGeminiFileSearchTool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> list[ToolInvokeMessage]:
        """
        Search documents in a file search store using semantic search.

        Args:
            tool_parameters: Dictionary containing:
                - file_search_store_name (required): Store to search
                - query (required): Search query or question
                - model (optional): Model to use
                - metadata_filter (optional): Filter expression
                - include_citations (optional): Include citation info (default: False)

        Returns:
            list[ToolInvokeMessage]: Result messages with answer and citations
        """
        try:
            client = self._get_client()
            from google.genai import types

            # Extract and validate required parameters
            store_name = tool_parameters.get("file_search_store_name", "").strip()
            if not store_name:
                raise ValueError("file_search_store_name is required")

            query = tool_parameters.get("query", "").strip()
            if not query:
                raise ValueError("query is required")

            # Get model (use parameter, then default, then fallback)
            model = tool_parameters.get("model", "").strip()
            if not model:
                model = self._get_default_model()

            # Get optional parameters
            metadata_filter_raw = tool_parameters.get("metadata_filter")
            include_citations = self._should_include_citations(
                tool_parameters.get("include_citations")
            )

            logger.info(f"Searching in store: {store_name} with query: {query}")

            # Build file search configuration
            file_search_config = types.FileSearch(
                file_search_store_names=[store_name]
            )

            metadata_filter = self._build_metadata_filter(metadata_filter_raw)
            if metadata_filter is not None:
                file_search_config.metadata_filter = metadata_filter
                logger.info("Using metadata filter: %s", metadata_filter_raw)

            # Build tool configuration
            tools = [types.Tool(file_search=file_search_config)]

            # Build user content properly for SDK 1.x
            contents = [
                types.Content(
                    role="user",
                    parts=[types.Part(text=query)],
                )
            ]

            # Perform search with content generation
            response = client.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(tools=tools),
            )

            logger.info("Search completed successfully")

            # Extract response text
            answer_text = response.text if hasattr(response, "text") else str(response)

            # Prepare response data
            response_data = {
                "query": query,
                "answer": answer_text,
                "store_name": store_name,
                "model": model,
                "include_citations": include_citations,
            }

            # Extract citation information if requested
            candidates = getattr(response, "candidates", None)
            if include_citations and candidates:
                try:
                    candidate = candidates[0]
                    if hasattr(candidate, "grounding_metadata"):
                        grounding_metadata = candidate.grounding_metadata

                        citations = []
                        if hasattr(grounding_metadata, "grounding_chunks"):
                            for chunk in grounding_metadata.grounding_chunks:
                                citation_info = {}
                                if hasattr(chunk, "retrieved_context"):
                                    ctx = chunk.retrieved_context
                                    if hasattr(ctx, "title"):
                                        citation_info["title"] = ctx.title
                                    if hasattr(ctx, "uri"):
                                        citation_info["uri"] = ctx.uri
                                if citation_info:
                                    citations.append(citation_info)

                        if citations:
                            response_data["citations"] = citations
                            logger.info(f"Found {len(citations)} citations")

                        response_data["grounding_metadata"] = str(grounding_metadata)
                except Exception as e:
                    logger.warning(f"Failed to extract citations: {e}")

            result_text = answer_text
            # result_text = f"Search Results:\n\n{answer_text}"

            if include_citations and response_data.get("citations"):
                citation_lines = []
                for idx, citation in enumerate(response_data["citations"], start=1):
                    title = citation.get("title") or "Document"
                    uri = citation.get("uri")
                    if uri:
                        citation_lines.append(f"{idx}. {title} - {uri}")
                    else:
                        citation_lines.append(f"{idx}. {title}")

                if citation_lines:
                    result_text += "\n\出典:\n" + "\n".join(citation_lines)

            return [
                self._create_text_message(result_text),
                self._create_json_message(response_data),
            ]

        except Exception as e:
            return self._handle_error(e, "search file search store")

    @staticmethod
    def _should_include_citations(value: Any, default: bool = False) -> bool:
        """Normalize include_citations parameter from UI/LLM inputs."""

        if value is None:
            return default

        if isinstance(value, bool):
            return value

        if isinstance(value, (int, float)):
            return bool(value)

        if isinstance(value, str):
            normalized = value.strip().lower()
            if not normalized:
                return default
            if normalized in {"true", "1", "yes", "y", "on"}:
                return True
            if normalized in {"false", "0", "no", "n", "off"}:
                return False

        return default

    @staticmethod
    def _build_metadata_filter(metadata_filter: Any) -> Any | None:
        if metadata_filter in (None, ""):
            return None

        try:
            from google import genai  # noqa: F401 - ensure package available
            from google.genai import types
        except Exception:  # pragma: no cover - SDK missing at test time
            logger.warning("google-genai not available; passing raw metadata_filter through")
            return metadata_filter

        accepted_classes = []
        for attr in ("FilterExpression", "MetadataFilter"):
            candidate = getattr(types, attr, None)
            if candidate is not None:
                accepted_classes.append(candidate)
                if isinstance(metadata_filter, candidate):
                    return metadata_filter

        if isinstance(metadata_filter, str):
            for creator in accepted_classes:
                try:
                    return creator(expression=metadata_filter)
                except Exception:
                    continue
            logger.warning("Unable to coerce metadata_filter string into Google types; returning raw")
            return metadata_filter

        return metadata_filter
