"""JoplinDropboxClient — read/write Joplin notes on Dropbox.

Fully backward-compatible with the Joplin sync format:
  /Apps/Joplin/{id}.md          — notes, folders, tags, note-tags
  /Apps/Joplin/.resource/{id}   — binary attachments
  /Apps/Joplin/.locks/          — distributed locks
  /Apps/Joplin/info.json        — sync target metadata
"""
from __future__ import annotations

import json
import uuid
from contextlib import contextmanager
from typing import Generator, List, Optional

import dropbox
import dropbox.exceptions
import dropbox.files

from .models import (
    Folder, Note, NoteTag, Resource, Tag, now_ms,
)
from .serializer import deserialize, serialize

JOPLIN_ROOT = "/Apps/Joplin"
INFO_PATH = f"{JOPLIN_ROOT}/info.json"
LOCKS_DIR = f"{JOPLIN_ROOT}/.locks"
RESOURCE_DIR = f"{JOPLIN_ROOT}/.resource"

# Sync target version this SDK produces — matches Joplin's current version
SYNC_VERSION = 3

# Lock type constants from Joplin's LockHandler
LOCK_TYPE_SYNC = 1
LOCK_TYPE_EXCLUSIVE = 2
CLIENT_TYPE = "desktop"


class JoplinDropboxClient:
    """Read and write Joplin notes stored on Dropbox.

    Usage::

        client = JoplinDropboxClient(dbx)
        with client.sync_lock():
            notebooks = client.list_notebooks()
            note = client.create_note("Hello", "world", notebooks[0].id)
    """

    def __init__(self, dbx: dropbox.Dropbox, client_id: Optional[str] = None):
        self._dbx = dbx
        self._client_id = client_id or uuid.uuid4().hex
        self._ensure_sync_target()

    # ------------------------------------------------------------------
    # Sync-target bootstrap
    # ------------------------------------------------------------------

    def _ensure_sync_target(self):
        """Write info.json if the sync target doesn't exist yet."""
        try:
            self._dbx.files_get_metadata(INFO_PATH)
        except dropbox.exceptions.ApiError:
            self._write_info_json()

    def _write_info_json(self):
        info = {
            "version": SYNC_VERSION,
            "e2ee": {"value": False, "updatedTime": now_ms()},
            "activeMasterKeyId": {"value": "", "updatedTime": 0},
            "masterKeys": [],
            "ppk": {"value": None, "updatedTime": 0},
            "appMinVersion": "1.0.0",
            "revisionServiceEnabled": {"value": True, "updatedTime": now_ms()},
            "revisionServiceTtlDays": {"value": 90, "updatedTime": now_ms()},
        }
        self._upload(INFO_PATH, json.dumps(info, indent=2).encode())

    # ------------------------------------------------------------------
    # Lock management
    # ------------------------------------------------------------------

    def _lock_path(self) -> str:
        return f"{LOCKS_DIR}/{LOCK_TYPE_SYNC}_{CLIENT_TYPE}_{self._client_id}.json"

    def _acquire_lock(self):
        payload = json.dumps({
            "type": LOCK_TYPE_SYNC,
            "clientType": CLIENT_TYPE,
            "clientId": self._client_id,
            "updatedTime": now_ms(),
        }).encode()
        self._upload(self._lock_path(), payload)

    def _release_lock(self):
        try:
            self._dbx.files_delete_v2(self._lock_path())
        except dropbox.exceptions.ApiError:
            pass

    @contextmanager
    def sync_lock(self) -> Generator[None, None, None]:
        """Context manager that holds a Joplin sync lock for the duration."""
        self._acquire_lock()
        try:
            yield
        finally:
            self._release_lock()

    # ------------------------------------------------------------------
    # Low-level Dropbox helpers
    # ------------------------------------------------------------------

    def _upload(self, path: str, data: bytes):
        self._dbx.files_upload(
            data,
            path,
            mode=dropbox.files.WriteMode.overwrite,
            mute=True,
        )

    def _download_text(self, path: str) -> str:
        _, resp = self._dbx.files_download(path)
        return resp.content.decode("utf-8")

    def _item_path(self, item_id: str) -> str:
        return f"{JOPLIN_ROOT}/{item_id}.md"

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def _list_all_items(self) -> list:
        """Download and deserialize every .md file in the Joplin root."""
        result = self._dbx.files_list_folder(JOPLIN_ROOT, recursive=False)
        entries = list(result.entries)
        while result.has_more:
            result = self._dbx.files_list_folder_continue(result.cursor)
            entries.extend(result.entries)

        items = []
        for entry in entries:
            if not isinstance(entry, dropbox.files.FileMetadata):
                continue
            if not entry.name.endswith(".md"):
                continue
            try:
                text = self._download_text(entry.path_display)
                item = deserialize(text)
                items.append(item)
            except Exception:
                pass  # Skip unrecognized or encrypted items
        return items

    def list_notebooks(self) -> List[Folder]:
        return [i for i in self._list_all_items() if isinstance(i, Folder)]

    def list_notes(self, notebook_id: Optional[str] = None) -> List[Note]:
        notes = [i for i in self._list_all_items() if isinstance(i, Note)]
        if notebook_id:
            notes = [n for n in notes if n.parent_id == notebook_id]
        return notes

    def get_note(self, note_id: str) -> Note:
        text = self._download_text(self._item_path(note_id))
        return deserialize(text)  # type: ignore[return-value]

    def list_tags(self) -> List[Tag]:
        return [i for i in self._list_all_items() if isinstance(i, Tag)]

    def list_note_tags(self) -> List[NoteTag]:
        return [i for i in self._list_all_items() if isinstance(i, NoteTag)]

    def get_tags_for_note(self, note_id: str) -> List[Tag]:
        note_tags = [nt for nt in self.list_note_tags() if nt.note_id == note_id]
        tag_ids = {nt.tag_id for nt in note_tags}
        return [t for t in self.list_tags() if t.id in tag_ids]

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def _save(self, item):
        self._upload(self._item_path(item.id), serialize(item).encode("utf-8"))
        return item

    def create_notebook(self, title: str, parent_id: str = "") -> Folder:
        t = now_ms()
        folder = Folder(title=title, parent_id=parent_id, created_time=t,
                        updated_time=t, user_created_time=t, user_updated_time=t)
        return self._save(folder)

    def update_notebook(self, folder: Folder, title: Optional[str] = None,
                        parent_id: Optional[str] = None) -> Folder:
        if title is not None:
            folder.title = title
        if parent_id is not None:
            folder.parent_id = parent_id
        folder.updated_time = now_ms()
        return self._save(folder)

    def create_note(self, title: str, body: str = "",
                    notebook_id: str = "") -> Note:
        t = now_ms()
        note = Note(title=title, body=body, parent_id=notebook_id,
                    created_time=t, updated_time=t,
                    user_created_time=t, user_updated_time=t)
        return self._save(note)

    def update_note(self, note: Note, title: Optional[str] = None,
                    body: Optional[str] = None,
                    notebook_id: Optional[str] = None) -> Note:
        if title is not None:
            note.title = title
        if body is not None:
            note.body = body
        if notebook_id is not None:
            note.parent_id = notebook_id
        note.updated_time = now_ms()
        return self._save(note)

    def delete_note(self, note_id: str):
        try:
            self._dbx.files_delete_v2(self._item_path(note_id))
        except dropbox.exceptions.ApiError as e:
            raise FileNotFoundError(f"Note {note_id} not found") from e

    def create_tag(self, title: str) -> Tag:
        t = now_ms()
        tag = Tag(title=title, created_time=t, updated_time=t,
                  user_created_time=t, user_updated_time=t)
        return self._save(tag)

    def tag_note(self, note_id: str, tag_id: str) -> NoteTag:
        t = now_ms()
        nt = NoteTag(note_id=note_id, tag_id=tag_id,
                     created_time=t, updated_time=t,
                     user_created_time=t, user_updated_time=t)
        return self._save(nt)

    def untag_note(self, note_id: str, tag_id: str):
        for nt in self.list_note_tags():
            if nt.note_id == note_id and nt.tag_id == tag_id:
                self._dbx.files_delete_v2(self._item_path(nt.id))
                return
        raise FileNotFoundError(f"NoteTag({note_id}, {tag_id}) not found")

    # ------------------------------------------------------------------
    # Resource (attachment) operations
    # ------------------------------------------------------------------

    def upload_resource(self, filename: str, mime: str, data: bytes) -> Resource:
        t = now_ms()
        ext = filename.rsplit(".", 1)[-1] if "." in filename else ""
        res = Resource(
            title=filename,
            filename=filename,
            mime=mime,
            file_extension=ext,
            size=len(data),
            created_time=t,
            updated_time=t,
            user_created_time=t,
            user_updated_time=t,
            blob_updated_time=t,
        )
        # Upload binary blob
        self._upload(f"{RESOURCE_DIR}/{res.id}", data)
        # Upload metadata
        self._save(res)
        return res

    def download_resource(self, resource_id: str) -> bytes:
        _, resp = self._dbx.files_download(f"{RESOURCE_DIR}/{resource_id}")
        return resp.content
