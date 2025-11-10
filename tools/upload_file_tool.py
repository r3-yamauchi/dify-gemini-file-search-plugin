# where: gemini_file_search/tools/upload_file_tool.py
# what: Upload and import a file directly to a file search store.
# why: Enable document ingestion with automatic chunking and indexing for RAG.

from __future__ import annotations

import base64
import binascii
import json
import logging
import mimetypes
import os
import tempfile
from pathlib import Path
from typing import Any

import httpx


from dify_plugin.entities.tool import ToolInvokeMessage

from . import _base

logger = logging.getLogger(__name__)

_DOWNLOAD_TIMEOUT_SECONDS = 30.0
_DOWNLOAD_CHUNK_SIZE = 512 * 1024
_MAX_FILE_SIZE_BYTES = 100 * 1024 * 1024


class UploadFileTool(_base.BaseGeminiFileSearchTool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> list[ToolInvokeMessage]:
        """
        Upload a file to a file search store with automatic import.

        Args:
            tool_parameters: Dictionary containing:
                - file_search_store_name (required): Target store name
                - file (required): File to upload
                - display_name (required): Name for citations
                - custom_metadata (optional): JSON array of metadata
                - max_tokens_per_chunk (optional): Chunking config
                - max_overlap_tokens (optional): Chunking config

        Returns:
            list[ToolInvokeMessage]: Result messages with operation details
        """
        try:
            client = self._get_client()

            # Extract and validate required parameters
            store_name = tool_parameters.get("file_search_store_name", "").strip()
            if not store_name:
                raise ValueError("file_search_store_name is required")

            display_name = tool_parameters.get("display_name", "").strip()
            if not display_name:
                raise ValueError("display_name is required")

            file_param = tool_parameters.get("file")
            if not file_param:
                raise ValueError("file is required")

            file_path, should_cleanup = self._resolve_file_path(file_param)

            try:
                self._validate_file_size(file_path)

                # Prepare config
                config = {"display_name": display_name}

                # Parse custom metadata if provided
                custom_metadata_input = tool_parameters.get("custom_metadata")
                custom_metadata = self._coerce_custom_metadata(custom_metadata_input)
                if custom_metadata is not None:
                    config["custom_metadata"] = custom_metadata

                # Parse chunking config if provided
                max_tokens = tool_parameters.get("max_tokens_per_chunk")
                max_overlap = tool_parameters.get("max_overlap_tokens")

                if max_tokens is not None or max_overlap is not None:
                    chunking_config = {"white_space_config": {}}
                    if max_tokens is not None:
                        chunking_config["white_space_config"]["max_tokens_per_chunk"] = int(max_tokens)
                    if max_overlap is not None:
                        chunking_config["white_space_config"]["max_overlap_tokens"] = int(max_overlap)
                    config["chunking_config"] = chunking_config

                logger.info(f"Uploading file to store: {store_name} with config: {config}")

                # Upload and import the file
                operation = client.file_search_stores.upload_to_file_search_store(
                    file=file_path,
                    file_search_store_name=store_name,
                    config=config,
                )

                logger.info(f"Upload initiated, operation: {operation.name}")

                # Wait for the operation to complete (synchronous polling)
                completed_operation = self._wait_for_operation(operation)

                logger.info("File upload and import completed successfully")

                # Prepare response
                response_data = {
                    "operation": "uploaded_and_imported",
                    "store_name": store_name,
                    "display_name": display_name,
                    "operation_name": operation.name,
                    "status": "completed",
                }

                document_name = self._extract_document_name(completed_operation)
                if document_name:
                    response_data["file_id"] = document_name
                    response_data["document_name"] = document_name

                # Extract result metadata if available
                if hasattr(completed_operation, "response"):
                    response_data["details"] = self._stringify_response(
                        completed_operation.response
                    )

                result_text = (
                    f"File '{display_name}' uploaded and imported successfully to store: {store_name}"
                )
                if document_name:
                    result_text += f"\nDocument ID: {document_name}"

                return [
                    self._create_text_message(result_text),
                    self._create_json_message(response_data),
                ]
            finally:
                if should_cleanup:
                    self._cleanup_temp_file(file_path)

        except Exception as e:
            return self._handle_error(e, "upload file to store")

    @staticmethod
    def _extract_document_name(operation: Any) -> str | None:
        response = getattr(operation, "response", None)
        if not response:
            return None

        if isinstance(response, dict):
            return response.get("document_name")

        return getattr(response, "document_name", None)

    @staticmethod
    def _stringify_response(response: Any) -> str:
        try:
            if hasattr(response, "model_dump"):
                return json.dumps(response.model_dump(), default=str)
            if isinstance(response, dict):
                return json.dumps(response)
        except Exception:
            pass
        return str(response)

    # --- File resolution helpers -------------------------------------------------

    def _resolve_file_path(self, file_info: Any) -> tuple[str, bool]:
        """Return a local filesystem path for the uploaded file.

        Returns (path, should_cleanup) so temporary files can be removed safely.
        """

        if isinstance(file_info, (str, os.PathLike)):
            return self._resolve_pathlike(file_info)

        serialized = self._serialize_file_info(file_info)

        explicit_path = serialized.get("path")
        if explicit_path:
            return self._resolve_pathlike(explicit_path)

        content = serialized.get("content") or serialized.get("data")
        if content:
            file_bytes = self._coerce_file_bytes(content)
            suffix = self._infer_suffix(serialized)
            return self._write_temp_file(file_bytes, suffix)

        url = serialized.get("url")
        if url:
            return self._download_remote_file(url, serialized, self._infer_suffix(serialized))

        upload_file_id = serialized.get("upload_file_id")
        if upload_file_id:
            inferred_url = f"https://upload.dify.ai/files/{upload_file_id}/download"
            return self._download_remote_file(inferred_url, serialized, self._infer_suffix(serialized))

        raise ValueError("file parameter must include a path, url, upload_file_id, or inline content")

    @staticmethod
    def _serialize_file_info(file_info: Any) -> dict[str, Any]:
        if isinstance(file_info, dict):
            return dict(file_info)

        exportable = {}
        for attr in ("path", "url", "content", "data", "filename", "name", "mime_type", "upload_file_id"):
            if hasattr(file_info, attr):
                exportable[attr] = getattr(file_info, attr)

        if exportable:
            return exportable

        if hasattr(file_info, "model_dump"):
            return dict(file_info.model_dump())

        raise ValueError("file parameter must be a mapping or expose upload metadata")

    @staticmethod
    def _coerce_file_bytes(value: Any) -> bytes:
        if isinstance(value, bytes):
            return value
        if isinstance(value, str):
            stripped = value.strip()
            try:
                return base64.b64decode(stripped, validate=True)
            except (binascii.Error, ValueError):
                return stripped.encode("utf-8")
        raise ValueError("inline file content must be bytes or base64-encoded text")

    def _resolve_pathlike(self, value: os.PathLike[str] | str) -> tuple[str, bool]:
        path_str = os.fspath(value).strip()
        if not path_str:
            raise ValueError("file path is empty")

        if path_str.startswith("http://") or path_str.startswith("https://"):
            return self._download_remote_file(path_str, None)

        expanded = os.path.expanduser(path_str)
        if not os.path.isfile(expanded):
            raise FileNotFoundError(f"{path_str} is not a valid file path")
        return expanded, False

    def _write_temp_file(self, payload: bytes, suffix: str | None) -> tuple[str, bool]:
        handle, temp_path = tempfile.mkstemp(suffix=suffix or "")
        with os.fdopen(handle, "wb") as tmp:
            tmp.write(payload)
        return temp_path, True

    def _download_remote_file(
        self,
        url: str,
        file_meta: dict[str, Any] | None,
        suffix: str | None = None,
    ) -> tuple[str, bool]:
        normalized = url.strip()
        if not normalized:
            raise ValueError("file url is empty")

        headers = self._prepare_request_headers(file_meta)
        timeout = httpx.Timeout(_DOWNLOAD_TIMEOUT_SECONDS)

        try:
            with httpx.stream("GET", normalized, headers=headers, timeout=timeout) as response:
                response.raise_for_status()
                handle, temp_path = tempfile.mkstemp(suffix=suffix or "")
                with os.fdopen(handle, "wb") as tmp:
                    for chunk in response.iter_bytes(_DOWNLOAD_CHUNK_SIZE):
                        if chunk:
                            tmp.write(chunk)
            return temp_path, True
        except httpx.HTTPError as exc:  # pragma: no cover - network failure path
            raise RuntimeError(f"failed to download file from {normalized}: {exc}") from exc

    @staticmethod
    def _prepare_request_headers(file_meta: dict[str, Any] | None) -> dict[str, str]:
        if not file_meta:
            return {}

        headers: dict[str, str] = {}
        raw_headers = file_meta.get("headers")
        if isinstance(raw_headers, dict):
            for key, value in raw_headers.items():
                if isinstance(key, str) and isinstance(value, str) and key.strip():
                    headers[key.strip()] = value

        auth_token = file_meta.get("authorization") or file_meta.get("auth")
        if isinstance(auth_token, str) and auth_token.strip():
            headers.setdefault("Authorization", auth_token.strip())

        return headers

    @staticmethod
    def _coerce_custom_metadata(value: Any) -> list[dict[str, Any]] | None:
        if value in (None, ""):
            return None

        payload = value
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except json.JSONDecodeError as exc:  # pragma: no cover - validation path
                raise ValueError(f"Invalid JSON in custom_metadata: {exc}") from exc

        if isinstance(payload, dict):
            payload = [payload]
        elif isinstance(payload, tuple):
            payload = list(payload)

        if not isinstance(payload, list):
            raise ValueError("custom_metadata must be a JSON array or list")

        return payload

    @staticmethod
    def _validate_file_size(path: str) -> None:
        try:
            size = os.path.getsize(path)
        except OSError as exc:
            raise ValueError(f"Unable to read file size for {path}: {exc}") from exc

        if size > _MAX_FILE_SIZE_BYTES:
            raise ValueError(
                "File exceeds Gemini File Search limit of 100 MB. "
                "Please upload a smaller file or split it into multiple documents."
            )

    @staticmethod
    def _cleanup_temp_file(path: str) -> None:
        try:
            Path(path).unlink(missing_ok=True)
        except Exception:  # pragma: no cover - best effort cleanup
            logger.warning("Failed to remove temporary file: %s", path)

    @staticmethod
    def _infer_suffix(file_data: dict[str, Any]) -> str | None:
        filename = file_data.get("filename") or file_data.get("name")
        if filename:
            suffix = Path(filename).suffix
            if suffix:
                return suffix

        mime_type = file_data.get("mime_type") or file_data.get("content_type")
        if mime_type:
            guessed = mimetypes.guess_extension(mime_type)
            if guessed:
                return guessed

        return None
