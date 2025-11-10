# where: gemini_file_search/tools/create_store_tool.py
# what: Create a new Gemini File Search Store.
# why: Initialize storage for document embeddings and enable RAG workflows.

from __future__ import annotations

import logging
from typing import Any

from dify_plugin.entities.tool import ToolInvokeMessage

from . import _base

logger = logging.getLogger(__name__)


class CreateStoreTool(_base.BaseGeminiFileSearchTool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> list[ToolInvokeMessage]:
        """
        Create a new file search store.

        Args:
            tool_parameters: Dictionary containing:
                - display_name (optional): Human-readable name for the store

        Returns:
            list[ToolInvokeMessage]: Result messages with store information
        """
        try:
            client = self._get_client()
            display_name = tool_parameters.get("display_name", "").strip()

            # Prepare config
            config = {}
            if display_name:
                config["display_name"] = display_name

            logger.info(f"Creating file search store with config: {config}")

            # Create the store
            file_search_store = client.file_search_stores.create(config=config if config else None)

            store_name = file_search_store.name
            logger.info(f"Successfully created file search store: {store_name}")

            # Prepare response
            response_data = {
                "store_name": store_name,
                "display_name": display_name if display_name else store_name,
                "operation": "created",
            }

            # Add creation timestamp if available
            if hasattr(file_search_store, "create_time"):
                response_data["create_time"] = str(file_search_store.create_time)

            result_text = f"File search store created successfully: {store_name}"
            if display_name:
                result_text += f" (Display Name: {display_name})"

            return [
                self._create_text_message(result_text),
                self._create_json_message(response_data),
            ]

        except Exception as e:
            return self._handle_error(e, "create file search store")
