# where: gemini_file_search/tools/_documents.py
# what: Helper utilities for normalizing Gemini File Search Document objects.
# why: Share document serialization logic across list/get tools without duplication.

from __future__ import annotations

from typing import Any


def resolve_document_name(
    store_name: str,
    document_name: Any | None = None,
    document_id: Any | None = None,
) -> str:
    """Return the fully-qualified document resource path for a store."""

    normalized_store = (store_name or "").strip()
    if not normalized_store:
        raise ValueError("file_search_store_name is required")
    normalized_store = normalized_store.rstrip("/")

    if document_name is not None:
        name_str = str(document_name).strip()
        if name_str:
            if not name_str.startswith(f"{normalized_store}/"):
                raise ValueError("document_name must belong to the provided store")
            return name_str

    if document_id is None:
        raise ValueError("document_name or document_id is required")

    identifier = str(document_id).strip()
    if not identifier:
        raise ValueError("document_id cannot be empty")

    normalized_identifier = identifier.strip("/")

    if normalized_identifier.startswith(normalized_store):
        return normalized_identifier

    if normalized_identifier.startswith("documents/") or normalized_identifier.startswith("fileSearchDocuments/"):
        suffix = normalized_identifier
    else:
        suffix = f"documents/{normalized_identifier.split('/')[-1]}"

    return f"{normalized_store}/{suffix}"


def serialize_document(document: Any) -> dict[str, Any]:
    """Convert a google.genai.types.Document into a plain dict for responses."""

    return {
        **_extract_identity_fields(document),
        **_extract_size_fields(document),
        **_extract_timestamp_fields(document),
        **_extract_metadata_fields(document),
    }


def _extract_identity_fields(document: Any) -> dict[str, Any]:
    result: dict[str, Any] = {}

    name = getattr(document, "name", None)
    if name:
        result["name"] = str(name)

    display_name = getattr(document, "display_name", None)
    if display_name:
        result["display_name"] = str(display_name)

    state = getattr(document, "state", None)
    if state:
        result["state"] = getattr(state, "name", None) or str(state)

    mime_type = getattr(document, "mime_type", None)
    if mime_type:
        result["mime_type"] = str(mime_type)

    return result


def _extract_size_fields(document: Any) -> dict[str, Any]:
    result: dict[str, Any] = {}

    size_bytes = getattr(document, "size_bytes", None)
    if size_bytes is not None:
        try:
            result["size_bytes"] = int(size_bytes)
        except (TypeError, ValueError):
            result["size_bytes"] = size_bytes

    return result


def _extract_timestamp_fields(document: Any) -> dict[str, Any]:
    result: dict[str, Any] = {}

    for attr in ("create_time", "update_time"):
        value = getattr(document, attr, None)
        if value is None:
            continue
        if hasattr(value, "isoformat"):
            result[attr] = value.isoformat()
        else:
            result[attr] = str(value)

    return result


def _extract_metadata_fields(document: Any) -> dict[str, Any]:
    metadata_entries = getattr(document, "custom_metadata", None)
    if not metadata_entries:
        return {}

    serialized_entries: list[dict[str, Any]] = []
    for entry in metadata_entries:
        if not entry:
            continue
        serialized = _serialize_metadata_entry(entry)
        if serialized:
            serialized_entries.append(serialized)

    if not serialized_entries:
        return {}

    return {"custom_metadata": serialized_entries}


def _serialize_metadata_entry(entry: Any) -> dict[str, Any]:
    result: dict[str, Any] = {}

    key = getattr(entry, "key", None)
    if key:
        result["key"] = str(key)

    numeric_value = getattr(entry, "numeric_value", None)
    if numeric_value is not None:
        result["numeric_value"] = numeric_value

    string_value = getattr(entry, "string_value", None)
    if string_value:
        result["string_value"] = str(string_value)

    string_list = getattr(entry, "string_list_value", None)
    if string_list:
        values = getattr(string_list, "values", None)
        if values is None and hasattr(string_list, "model_dump"):
            values = (string_list.model_dump() or {}).get("values")
        if values is None and hasattr(string_list, "__iter__"):
            values = list(string_list)
        if values:
            result["string_list_value"] = list(values)

    return result
