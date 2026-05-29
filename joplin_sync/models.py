"""Dataclasses matching Joplin's item model types."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field

# Matches Joplin's ModelType enum in BaseModel.ts
TYPE_NOTE = 1
TYPE_FOLDER = 2
TYPE_RESOURCE = 4
TYPE_TAG = 5
TYPE_NOTE_TAG = 6
TYPE_MASTER_KEY = 9
TYPE_REVISION = 13

MARKUP_MARKDOWN = 1
MARKUP_HTML = 2


def new_id() -> str:
    return uuid.uuid4().hex  # 32-char lowercase hex, no dashes


def now_ms() -> int:
    import time
    return int(time.time() * 1000)


@dataclass
class Folder:
    id: str = field(default_factory=new_id)
    title: str = ""
    parent_id: str = ""
    created_time: int = field(default_factory=now_ms)
    updated_time: int = field(default_factory=now_ms)
    user_created_time: int = 0
    user_updated_time: int = 0
    encryption_cipher_text: str = ""
    encryption_applied: int = 0
    is_shared: int = 0
    share_id: str = ""
    icon: str = ""
    master_key_id: str = ""
    user_data: str = ""
    deleted_time: int = 0
    type_: int = TYPE_FOLDER


@dataclass
class Note:
    id: str = field(default_factory=new_id)
    title: str = ""
    body: str = ""
    parent_id: str = ""
    created_time: int = field(default_factory=now_ms)
    updated_time: int = field(default_factory=now_ms)
    is_conflict: int = 0
    latitude: float = 0.0
    longitude: float = 0.0
    altitude: float = 0.0
    author: str = ""
    source_url: str = ""
    is_todo: int = 0
    todo_due: int = 0
    todo_completed: int = 0
    source: str = "joplin-desktop"
    source_application: str = "net.cozic.joplin-desktop"
    application_data: str = ""
    order: int = 0
    user_created_time: int = 0
    user_updated_time: int = 0
    encryption_cipher_text: str = ""
    encryption_applied: int = 0
    markup_language: int = MARKUP_MARKDOWN
    is_shared: int = 0
    share_id: str = ""
    conflict_original_id: str = ""
    master_key_id: str = ""
    user_data: str = ""
    type_: int = TYPE_NOTE


@dataclass
class Tag:
    id: str = field(default_factory=new_id)
    title: str = ""
    created_time: int = field(default_factory=now_ms)
    updated_time: int = field(default_factory=now_ms)
    user_created_time: int = 0
    user_updated_time: int = 0
    encryption_cipher_text: str = ""
    encryption_applied: int = 0
    is_shared: int = 0
    parent_id: str = ""
    master_key_id: str = ""
    user_data: str = ""
    type_: int = TYPE_TAG


@dataclass
class NoteTag:
    id: str = field(default_factory=new_id)
    note_id: str = ""
    tag_id: str = ""
    created_time: int = field(default_factory=now_ms)
    updated_time: int = field(default_factory=now_ms)
    user_created_time: int = 0
    user_updated_time: int = 0
    encryption_cipher_text: str = ""
    encryption_applied: int = 0
    is_shared: int = 0
    master_key_id: str = ""
    user_data: str = ""
    type_: int = TYPE_NOTE_TAG


@dataclass
class Resource:
    id: str = field(default_factory=new_id)
    title: str = ""
    mime: str = ""
    filename: str = ""
    file_extension: str = ""
    size: int = 0
    created_time: int = field(default_factory=now_ms)
    updated_time: int = field(default_factory=now_ms)
    user_created_time: int = 0
    user_updated_time: int = 0
    encryption_cipher_text: str = ""
    encryption_applied: int = 0
    encryption_blob_encrypted: int = 0
    is_shared: int = 0
    share_id: str = ""
    master_key_id: str = ""
    user_data: str = ""
    blob_updated_time: int = 0
    ocr_status: int = 0
    ocr_text: str = ""
    ocr_details: str = ""
    ocr_error: str = ""
    type_: int = TYPE_RESOURCE
