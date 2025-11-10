# where: gemini_file_search/tools/_base.py
# what: Shared base class for all Gemini File Search tools.
# why: Reuse client creation, operation polling, and error handling logic.

from __future__ import annotations

import atexit
import logging
import time
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

logger = logging.getLogger(__name__)

DEFAULT_POLL_INTERVAL_SECONDS = 2.0
DEFAULT_MAX_POLL_ATTEMPTS = 150  # 5 minutes with 2-second intervals


class BaseGeminiFileSearchTool(Tool):
    """Base class for Gemini File Search tools with shared client and polling logic."""

    def _get_client(self):
        """
        Get or create a Gemini client instance using credentials from runtime.

        Returns:
            google.genai.Client: Initialized Gemini client

        Raises:
            Exception: If client creation fails
        """
        # Check if we already have a client cached
        client = getattr(self, "_gemini_client", None)
        if client is not None:
            return client

        credentials = getattr(self.runtime, "credentials", {}) or {}
        api_key = credentials.get("api_key", "").strip()

        if not api_key:
            raise ValueError("Gemini API key is required in provider credentials")

        try:
            from google import genai

            client = genai.Client(api_key=api_key)
            self._gemini_client = client

            # Register cleanup on exit
            if not getattr(self, "_gemini_client_registered", False):
                atexit.register(self._close_client)
                self._gemini_client_registered = True

            return client

        except ImportError as e:
            logger.exception("Failed to import google-genai SDK")
            raise ImportError(
                "Google Gemini SDK not installed. Please install google-genai>=1.49.0"
            ) from e
        except Exception as e:
            logger.exception("Failed to create Gemini client")
            raise

    def _close_client(self) -> None:
        """Close the Gemini client if it exists."""
        client = getattr(self, "_gemini_client", None)
        if client is not None:
            try:
                # The genai.Client doesn't have an explicit close method,
                # but we can clean up the reference
                self._gemini_client = None
                logger.debug("Gemini client reference cleaned up")
            except Exception:
                logger.exception("Failed to clean up Gemini client")

    def __del__(self):
        """Cleanup when the tool instance is destroyed."""
        self._close_client()

    def _get_default_model(self) -> str:
        """
        Get the default model from credentials or use fallback.

        Returns:
            str: Model name to use
        """
        credentials = getattr(self.runtime, "credentials", {}) or {}
        default_model = credentials.get("default_model", "").strip()
        return default_model or "gemini-2.5-flash"

    def _wait_for_operation(
        self,
        operation,
        poll_interval: float = DEFAULT_POLL_INTERVAL_SECONDS,
        max_attempts: int = DEFAULT_MAX_POLL_ATTEMPTS,
    ) -> Any:
        """
        Wait for a long-running operation to complete using synchronous polling.

        Args:
            operation: The operation object returned by Gemini API
            poll_interval: Time to wait between polls in seconds
            max_attempts: Maximum number of polling attempts

        Returns:
            The completed operation object

        Raises:
            TimeoutError: If operation doesn't complete within max_attempts
            Exception: If operation fails
        """
        client = self._get_client()
        attempts = 0

        while not operation.done and attempts < max_attempts:
            time.sleep(poll_interval)
            operation = client.operations.get(operation)
            attempts += 1

            if attempts % 10 == 0:
                logger.info(f"Still waiting for operation... (attempt {attempts}/{max_attempts})")

        if not operation.done:
            raise TimeoutError(
                f"Operation did not complete within {max_attempts * poll_interval} seconds"
            )

        # Check if operation has an error
        if hasattr(operation, "error") and operation.error:
            error_msg = str(operation.error)
            logger.error(f"Operation failed: {error_msg}")
            raise Exception(f"Operation failed: {error_msg}")

        logger.info("Operation completed successfully")
        return operation

    def _create_text_message(self, text: str) -> ToolInvokeMessage:
        """
        Create a text message for tool output.

        Args:
            text: The text content

        Returns:
            ToolInvokeMessage: Text message
        """
        return self.create_text_message(text)

    def _create_json_message(self, data: dict[str, Any]) -> ToolInvokeMessage:
        """
        Create a JSON message for tool output.

        Args:
            data: Dictionary to serialize as JSON

        Returns:
            ToolInvokeMessage: JSON message
        """
        return self.create_json_message(data)

    def _handle_error(self, error: Exception, context: str) -> list[ToolInvokeMessage]:
        """
        Handle errors and create appropriate error messages.

        Args:
            error: The exception that occurred
            context: Description of what was being attempted

        Returns:
            list[ToolInvokeMessage]: Error messages
        """
        error_msg = str(error)
        logger.exception(f"Error in {context}: {error_msg}")

        # Provide helpful hints for common errors
        hints = []
        if "API key" in error_msg or "authentication" in error_msg.lower():
            hints.append("Hint: Check that your Gemini API key is valid and has not expired")
        elif "quota" in error_msg.lower() or "rate limit" in error_msg.lower():
            hints.append("Hint: You may have exceeded your API quota or rate limit")
        elif "not found" in error_msg.lower():
            hints.append("Hint: The specified resource may not exist or has been deleted")
        elif "timeout" in error_msg.lower():
            hints.append("Hint: The operation took too long. Try again or check your network connection")

        full_message = f"Error in {context}: {error_msg}"
        if hints:
            full_message += "\n\n" + "\n".join(hints)

        return [self.create_text_message(full_message)]
