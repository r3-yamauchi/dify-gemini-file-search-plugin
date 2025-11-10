# where: gemini_file_search/tools/list_stores_tool.py
# what: List all file search stores in the project.
# why: Allow users to discover and manage their existing stores.

from __future__ import annotations

import logging
from typing import Any


from dify_plugin.entities.tool import ToolInvokeMessage

from . import _base

logger = logging.getLogger(__name__)


class ListStoresTool(_base.BaseGeminiFileSearchTool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> list[ToolInvokeMessage]:
        """
        List all file search stores in the project.

        Args:
            tool_parameters: Empty dictionary (no parameters needed)

        Returns:
            list[ToolInvokeMessage]: Result messages with store list
        """
        try:
            client = self._get_client()

            logger.info("Listing all file search stores")

            # List all stores
            stores = list(client.file_search_stores.list())

            logger.info(f"Found {len(stores)} file search stores")

            # Prepare store information
            store_list = []
            for store in stores:
                store_info = {
                    "name": store.name,
                }

                # Add display name if available
                if hasattr(store, "display_name") and store.display_name:
                    store_info["display_name"] = store.display_name

                # Add creation time if available
                if hasattr(store, "create_time"):
                    store_info["create_time"] = str(store.create_time)

                store_list.append(store_info)

            response_data = {
                "stores": store_list,
                "total_count": len(store_list),
            }

            # Create human-readable summary
            if not store_list:
                result_text = "No file search stores found."
            else:
                result_text = f"Found {len(store_list)} file search store(s):\n\n"
                for store in store_list:
                    display_name = store.get("display_name", store["name"])
                    result_text += f"- {display_name} ({store['name']})\n"

            return [
                self._create_text_message(result_text),
                self._create_json_message(response_data),
            ]

        except Exception as e:
            return self._handle_error(e, "list file search stores")
