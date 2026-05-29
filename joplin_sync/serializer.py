"""Serialize/deserialize Joplin items to/from the .md sync file format.

Format (from Joplin's BaseItem.ts):
  - Line 1: title
  - Blank line
  - For notes: body lines, blank line
  - Metadata block: "key: value" lines (one per line), last line is "type_: N"

Timestamps are stored as ISO-8601 with milliseconds: 2024-01-15T14:30:45.123Z
Newlines in metadata values are escaped as \\n / \\r.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from .models import (
    TYPE_FOLDER, TYPE_NOTE, TYPE_NOTE_TAG, TYPE_RESOURCE, TYPE_TAG,
    Folder, Note, NoteTag, Resource, Tag,
)

_TYPE_MAP = {
    TYPE_NOTE: Note,
    TYPE_FOLDER: Folder,
    TYPE_TAG: Tag,
    TYPE_RESOURCE: Resource,
    TYPE_NOTE_TAG: NoteTag,
}

_TS_FMT = "%Y-%m-%dT%H:%M:%S.%fZ"


def _ts_to_str(ms: int) -> str:
    if not ms:
        return ""
    dt = datetime.fromtimestamp(ms / 1000, tz=timezone.utc)
    # Format with exactly 3 ms digits
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


def _str_to_ts(s: str) -> int:
    if not s:
        return 0
    try:
        # Handle both 3-digit and 6-digit fractional seconds
        dt = datetime.strptime(s.rstrip("Z") + "Z", _TS_FMT)
        return int(dt.replace(tzinfo=timezone.utc).timestamp() * 1000)
    except ValueError:
        return 0


_TIMESTAMP_FIELDS = {
    "created_time", "updated_time", "user_created_time", "user_updated_time",
    "blob_updated_time", "deleted_time",
}
_INT_FIELDS = {
    "is_conflict", "is_todo", "todo_due", "todo_completed", "encryption_applied",
    "is_shared", "markup_language", "order", "size", "type_", "todo_completed",
    "encryption_blob_encrypted", "ocr_status",
}
_FLOAT_FIELDS = {"latitude", "longitude", "altitude"}


def _coerce(key: str, raw: str) -> Any:
    if key in _TIMESTAMP_FIELDS:
        # Joplin stores timestamps as either ISO strings or plain integers
        if re.match(r"^\d+$", raw):
            return int(raw)
        return _str_to_ts(raw)
    if key in _INT_FIELDS:
        try:
            return int(raw)
        except ValueError:
            return 0
    if key in _FLOAT_FIELDS:
        try:
            return float(raw)
        except ValueError:
            return 0.0
    # Unescape newlines in string metadata values
    return raw.replace("\\n", "\n").replace("\\r", "\r")


def _format_value(key: str, value: Any) -> str:
    if key in _TIMESTAMP_FIELDS:
        if isinstance(value, int):
            return _ts_to_str(value) if value else ""
        return str(value)
    if isinstance(value, float):
        if key in ("latitude", "longitude"):
            return f"{value:.8f}"
        return f"{value:.4f}"
    # Escape newlines in string metadata
    s = str(value) if value is not None else ""
    return s.replace("\r", "\\r").replace("\n", "\\n")


def serialize(item) -> str:
    """Serialize a Joplin model instance to its sync file text content."""
    d = item.__dict__.copy()
    type_ = d.pop("type_")
    title = d.pop("title", "")
    body = d.pop("body", None)  # Only Note has body

    lines = [title, ""]

    if body is not None:
        lines.append(body)
        lines.append("")

    # Write all remaining fields, type_ goes last
    for key, value in d.items():
        lines.append(f"{key}: {_format_value(key, value)}")
    lines.append(f"type_: {type_}")

    return "\n".join(lines)


def deserialize(text: str):
    """Parse a Joplin sync file and return the appropriate model instance."""
    lines = text.split("\n")

    # Parse metadata from the bottom up
    props: dict[str, Any] = {}
    meta_start = len(lines)
    for i in range(len(lines) - 1, -1, -1):
        m = re.match(r"^(\w+): (.*)$", lines[i])
        if m:
            key, raw = m.group(1), m.group(2)
            if key not in props:
                props[key] = _coerce(key, raw)
            meta_start = i
        elif lines[i] == "" and i == meta_start - 1:
            # Allow one blank line above metadata block
            meta_start = i
        else:
            break

    type_ = props.get("type_", 0)
    klass = _TYPE_MAP.get(type_)
    if klass is None:
        raise ValueError(f"Unknown Joplin item type: {type_}")

    # Title is always line 0
    title = lines[0] if lines else ""
    props["title"] = title

    # Body exists only for notes (type 1): everything between line 2 and meta_start
    if type_ == TYPE_NOTE:
        body_lines = lines[2:meta_start]
        # Strip trailing blank line separator
        while body_lines and body_lines[-1] == "":
            body_lines.pop()
        props["body"] = "\n".join(body_lines)

    # Build instance, ignoring unknown fields
    import dataclasses
    known = {f.name for f in dataclasses.fields(klass)}
    filtered = {k: v for k, v in props.items() if k in known}
    return klass(**filtered)
