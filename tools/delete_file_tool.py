# where: gemini_file_search/tools/delete_file_tool.py
# what: Delete a single document from a Gemini File Search store.
# why: Allow workflows to remove outdated or sensitive files without dropping the entire store.

from __future__ import annotations

import logging
from typing import Any

from dify_plugin.entities.tool import ToolInvokeMessage

from . import _base, _documents

logger = logging.getLogger(__name__)


class DeleteFileTool(_base.BaseGeminiFileSearchTool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> list[ToolInvokeMessage]:
        try:
            store_name = tool_parameters.get("file_search_store_name", "").strip()
            if not store_name:
                raise ValueError("file_search_store_name is required")

            document_name = _documents.resolve_document_name(
                store_name,
                tool_parameters.get("document_name"),
                tool_parameters.get("document_id"),
            )

            confirm = self._normalize_boolean(tool_parameters.get("confirm"))
            if not confirm:
                raise ValueError("confirm must be true to delete a document")

            client = self._get_client()
            force = self._normalize_boolean(tool_parameters.get("force"))
            config = self._build_delete_config(force)

            logger.info(
                "Deleting document %s from store %s (force=%s)",
                document_name,
                store_name,
                force,
            )

            client.file_search_stores.documents.delete(name=document_name, config=config)

            response_data = {
                "operation": "deleted",
                "store_name": store_name,
                "document_name": document_name,
                "forced": force,
            }

            message = f"Document '{document_name}' deleted from store '{store_name}'."
            if force:
                message += " Force deletion enabled."

            return [
                self._create_text_message(message),
                self._create_json_message(response_data),
            ]

        except Exception as exc:  # pragma: no cover - integration paths
            return self._handle_error(exc, "delete document from store")

    @staticmethod
    def _normalize_boolean(value: Any) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return value != 0
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"", "default"}:
                return False
            if normalized in {"true", "1", "yes", "y", "on"}:
                return True
            if normalized in {"false", "0", "no", "n", "off"}:
                return False
        return bool(value)

    @staticmethod
    def _build_delete_config(force: bool) -> Any | None:
        if not force:
            return None

        try:  # pragma: no cover - SDK absent in CI
            from google.genai import types

            return types.DeleteDocumentConfig(force=True)
        except Exception:
            return {"force": True}
