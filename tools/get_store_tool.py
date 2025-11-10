# where: gemini_file_search/tools/get_store_tool.py
# what: Get detailed information about a specific file search store.
# why: Allow users to inspect store properties and metadata.

from __future__ import annotations

import logging
from typing import Any


from dify_plugin.entities.tool import ToolInvokeMessage

from . import _base

logger = logging.getLogger(__name__)


class GetStoreTool(_base.BaseGeminiFileSearchTool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> list[ToolInvokeMessage]:
        """
        Get details of a specific file search store.

        Args:
            tool_parameters: Dictionary containing:
                - file_search_store_name (required): Store name to retrieve

        Returns:
            list[ToolInvokeMessage]: Result messages with store details
        """
        try:
            client = self._get_client()

            # Extract and validate required parameter
            store_name = tool_parameters.get("file_search_store_name", "").strip()
            if not store_name:
                raise ValueError("file_search_store_name is required")

            logger.info(f"Getting details for store: {store_name}")

            # Get the store
            store = client.file_search_stores.get(name=store_name)

            logger.info(f"Successfully retrieved store: {store_name}")

            # Prepare store information
            store_info = {
                "name": store.name,
            }

            # Add display name if available
            if hasattr(store, "display_name") and store.display_name:
                store_info["display_name"] = store.display_name

            # Add creation time if available
            if hasattr(store, "create_time"):
                store_info["create_time"] = str(store.create_time)

            # Add update time if available
            if hasattr(store, "update_time"):
                store_info["update_time"] = str(store.update_time)

            # Create human-readable summary
            display_name = store_info.get("display_name", store_name)
            result_text = f"File Search Store: {display_name}\n"
            result_text += f"Name: {store_name}\n"

            if "create_time" in store_info:
                result_text += f"Created: {store_info['create_time']}\n"

            if "update_time" in store_info:
                result_text += f"Updated: {store_info['update_time']}\n"

            return [
                self._create_text_message(result_text),
                self._create_json_message(store_info),
            ]

        except Exception as e:
            return self._handle_error(e, "get file search store details")
