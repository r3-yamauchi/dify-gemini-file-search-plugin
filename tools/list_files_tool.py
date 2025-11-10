# where: gemini_file_search/tools/list_files_tool.py
# what: List documents stored inside a Gemini File Search store.
# why: Help users inspect indexed files before querying or pruning content.

from __future__ import annotations

import logging
from typing import Any

from dify_plugin.entities.tool import ToolInvokeMessage

from . import _base, _documents

logger = logging.getLogger(__name__)

_MAX_PAGE_SIZE = 100


class ListFilesTool(_base.BaseGeminiFileSearchTool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> list[ToolInvokeMessage]:
        """List documents that belong to a single file search store."""

        try:
            client = self._get_client()

            store_name = tool_parameters.get("file_search_store_name", "").strip()
            if not store_name:
                raise ValueError("file_search_store_name is required")

            page_size = self._normalize_page_size(tool_parameters.get("page_size"))
            page_token = self._normalize_page_token(tool_parameters.get("page_token"))

            config = None
            if page_size is not None or page_token is not None:
                config_kwargs: dict[str, Any] = {}
                if page_size is not None:
                    config_kwargs["page_size"] = page_size
                if page_token is not None:
                    config_kwargs["page_token"] = page_token

                from google.genai import types  # Imported lazily for tests without SDK

                config = types.ListDocumentsConfig(**config_kwargs)

            logger.info(
                "Listing documents in store %s (page_size=%s, page_token=%s)",
                store_name,
                page_size if page_size is not None else "default",
                page_token or "",
            )

            pager = client.file_search_stores.documents.list(parent=store_name, config=config)
            current_page = list(pager.page or [])
            documents = [_documents.serialize_document(doc) for doc in current_page]

            next_page_token = None
            pager_config = getattr(pager, "config", None)
            if isinstance(pager_config, dict):
                next_page_token = pager_config.get("page_token") or None

            response_data = {
                "store_name": store_name,
                "documents": documents,
                "count": len(documents),
                "next_page_token": next_page_token,
            }

            result_text = self._create_summary(store_name, documents, next_page_token)

            return [
                self._create_text_message(result_text),
                self._create_json_message(response_data),
            ]

        except Exception as exc:  # pragma: no cover - exercised via integration
            return self._handle_error(exc, "list documents in store")

    @staticmethod
    def _normalize_page_size(value: Any) -> int | None:
        """Validate and clamp the requested page size to safe bounds."""

        if value in (None, ""):
            return None

        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return None
            value = stripped

        try:
            parsed = int(value)  # type: ignore[arg-type]
        except (TypeError, ValueError) as err:
            raise ValueError("page_size must be an integer") from err

        if parsed <= 0:
            raise ValueError("page_size must be greater than zero")

        if parsed > _MAX_PAGE_SIZE:
            logger.info("page_size %s exceeded max; clamping to %s", parsed, _MAX_PAGE_SIZE)
            parsed = _MAX_PAGE_SIZE

        return parsed

    @staticmethod
    def _normalize_page_token(value: Any) -> str | None:
        if value in (None, ""):
            return None
        if isinstance(value, str):
            trimmed = value.strip()
            return trimmed or None
        return str(value)

    @staticmethod
    def _create_summary(
        store_name: str,
        documents: list[dict[str, Any]],
        next_page_token: str | None,
    ) -> str:
        if not documents:
            summary = f"No documents found in store '{store_name}'."
        else:
            lines = [f"Documents in store '{store_name}':"]
            for doc in documents:
                display = doc.get("display_name") or doc.get("name") or "(unnamed)"
                state = doc.get("state", "UNKNOWN")
                size = doc.get("size_bytes")
                if isinstance(size, (int, float)):
                    size_desc = f"{int(size)} bytes"
                elif size is not None:
                    size_desc = str(size)
                else:
                    size_desc = "size unknown"
                lines.append(f"- {display} [{state}] ({size_desc})")
            summary = "\n".join(lines)

        if next_page_token:
            summary += f"\n\nNext page token: {next_page_token}"

        return summary
