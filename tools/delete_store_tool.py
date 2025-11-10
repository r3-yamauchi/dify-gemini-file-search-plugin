# where: gemini_file_search/tools/delete_store_tool.py
# what: Delete a file search store and all its data.
# why: Allow users to clean up resources and remove unused stores.

from __future__ import annotations

import logging
from typing import Any


from dify_plugin.entities.tool import ToolInvokeMessage

from . import _base

logger = logging.getLogger(__name__)


class DeleteStoreTool(_base.BaseGeminiFileSearchTool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> list[ToolInvokeMessage]:
        """
        Delete a file search store.

        Args:
            tool_parameters: Dictionary containing:
                - file_search_store_name (required): Store name to delete
                - force (optional): Force deletion flag

        Returns:
            list[ToolInvokeMessage]: Result messages with deletion status
        """
        try:
            client = self._get_client()

            # Extract and validate required parameter
            store_name = tool_parameters.get("file_search_store_name", "").strip()
            if not store_name:
                raise ValueError("file_search_store_name is required")

            # Get optional force flag
            force = self._normalize_force_flag(tool_parameters.get("force"))

            logger.info(f"Deleting store: {store_name} (force={force})")

            # Build config if force is enabled
            config = None
            if force:
                config = {"force": True}

            # Delete the store
            client.file_search_stores.delete(name=store_name, config=config)

            logger.info(f"Successfully deleted store: {store_name}")

            # Prepare response
            response_data = {
                "operation": "deleted",
                "store_name": store_name,
                "forced": force,
            }

            result_text = f"File search store '{store_name}' has been deleted successfully."
            if force:
                result_text += " (Force deletion was enabled)"

            return [
                self._create_text_message(result_text),
                self._create_json_message(response_data),
            ]

        except Exception as e:
            return self._handle_error(e, "delete file search store")

    @staticmethod
    def _normalize_force_flag(value: Any) -> bool:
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
