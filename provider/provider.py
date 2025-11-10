# where: gemini_file_search/provider/provider.py
# what: Validates Gemini API credentials by creating a test client connection.
# why: Ensure the API key is valid before allowing workflows to use the tools.

from __future__ import annotations

import logging
from typing import Any

from dify_plugin import ToolProvider
from dify_plugin.errors.tool import ToolProviderCredentialValidationError

logger = logging.getLogger(__name__)


class GeminiFileSearchProvider(ToolProvider):
    def _validate_credentials(self, credentials: dict[str, Any]) -> None:
        """
        Validate the Gemini API credentials by attempting to create a client.

        Args:
            credentials: Dictionary containing 'api_key' and optional 'default_model'

        Raises:
            ToolProviderCredentialValidationError: If credentials are invalid
        """
        api_key = credentials.get("api_key", "").strip()
        if not api_key:
            raise ToolProviderCredentialValidationError("API key is required")

        # Validate API key format (basic check)
        if len(api_key) < 20:
            raise ToolProviderCredentialValidationError(
                "API key appears to be invalid (too short)"
            )

        try:
            # Import here to avoid loading the SDK if not needed
            from google import genai

            # Create a client instance to validate the API key
            client = genai.Client(api_key=api_key)

            # Try to list file search stores as a validation check
            # This will raise an exception if the API key is invalid
            list = client.file_search_stores.list()

            logger.info("Gemini API credentials validated successfully")

        except ImportError as e:
            logger.exception("Failed to import google-genai SDK")
            raise ToolProviderCredentialValidationError(
                "Google Gemini SDK not installed. Please install google-genai>=1.49.0"
            ) from e
        except Exception as e:
            logger.exception("Failed to validate Gemini API credentials")
            error_msg = str(e)
            if "API key" in error_msg or "authentication" in error_msg.lower():
                raise ToolProviderCredentialValidationError(
                    f"Invalid Gemini API key: {error_msg}"
                ) from e
            raise ToolProviderCredentialValidationError(
                f"Failed to connect to Gemini API: {error_msg}"
            ) from e
