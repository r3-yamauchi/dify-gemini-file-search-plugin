# where: gemini_file_search/tools/get_file_tool.py
# what: Fetch metadata for a single Gemini File Search document.
# why: Allow workflows to inspect ingestion state, timestamps, and metadata of one file.

from __future__ import annotations

import logging
from typing import Any

from dify_plugin.entities.tool import ToolInvokeMessage

from . import _base, _documents

logger = logging.getLogger(__name__)


class GetFileTool(_base.BaseGeminiFileSearchTool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> list[ToolInvokeMessage]:
        """Retrieve metadata for an individual document inside a store."""

        try:
            client = self._get_client()

            store_name = tool_parameters.get("file_search_store_name", "").strip()
            if not store_name:
                raise ValueError("file_search_store_name is required")

            document_name = _documents.resolve_document_name(
                store_name,
                tool_parameters.get("document_name"),
                tool_parameters.get("document_id"),
            )

            logger.info("Getting document %s in store %s", document_name, store_name)

            document = client.file_search_stores.documents.get(name=document_name)
            document_payload = _documents.serialize_document(document)

            summary = self._format_summary(document_payload)

            response_data = {
                "store_name": store_name,
                "document": document_payload,
            }

            return [
                self._create_text_message(summary),
                self._create_json_message(response_data),
            ]

        except Exception as exc:  # pragma: no cover - exercised via integration
            return self._handle_error(exc, "get document metadata")

    @staticmethod
    def _format_summary(document: dict[str, Any]) -> str:
        name = document.get("name") or "(unknown)"
        display = document.get("display_name") or "(no display name)"
        state = document.get("state", "UNKNOWN")
        size = document.get("size_bytes")
        created = document.get("create_time", "unknown")
        updated = document.get("update_time")

        if isinstance(size, (int, float)):
            size_desc = f"{int(size)} bytes"
        elif size is not None:
            size_desc = str(size)
        else:
            size_desc = "size unknown"

        summary_lines = [
            f"Document: {display}",
            f"Name: {name}",
            f"State: {state}",
            f"Size: {size_desc}",
            f"Created: {created}",
        ]

        if updated:
            summary_lines.append(f"Updated: {updated}")

        metadata = document.get("custom_metadata") or []
        if metadata:
            summary_lines.append(f"Metadata entries: {len(metadata)}")

        return "\n".join(summary_lines)
