# joplin-sync-dropbox

Python SDK for reading and writing [Joplin](https://joplinapp.org/) notes stored on Dropbox. Fully backward-compatible with Joplin's sync format — files written by this library are readable by the Joplin desktop, mobile, and CLI apps, and vice-versa.

## Install

```bash
pip install joplin-sync-dropbox
```

Or from source:

```bash
pip install .
```

## Dropbox authentication

You need a Dropbox app key. Create one at <https://www.dropbox.com/developers/apps>:

1. Click **Create app** → Scoped access → Full Dropbox.
2. On the **Permissions** tab enable `files.metadata.read` and `files.content.read` / `files.content.write`, then click **Submit**.
3. Copy the **App key** from the Settings tab.

Then authenticate (one-time, tokens are saved to `.dropbox_tokens.json`):

```python
import json
from pathlib import Path
import dropbox
from dropbox.oauth import DropboxOAuth2FlowNoRedirect

APP_KEY = "your_app_key_here"
TOKEN_FILE = Path(".dropbox_tokens.json")

def get_dropbox_client(app_key: str) -> dropbox.Dropbox:
    if TOKEN_FILE.exists():
        tokens = json.loads(TOKEN_FILE.read_text())
    else:
        flow = DropboxOAuth2FlowNoRedirect(app_key, use_pkce=True, token_access_type="offline")
        print("Visit:", flow.start())
        result = flow.finish(input("Authorization code: ").strip())
        tokens = {"refresh_token": result.refresh_token}
        TOKEN_FILE.write_text(json.dumps(tokens))
        TOKEN_FILE.chmod(0o600)

    return dropbox.Dropbox(oauth2_refresh_token=tokens["refresh_token"], app_key=app_key)
```

## Usage

```python
from joplin_sync import JoplinDropboxClient

dbx = get_dropbox_client(APP_KEY)
client = JoplinDropboxClient(dbx)

# All write operations should run inside a sync lock
with client.sync_lock():

    # Notebooks
    nb = client.create_notebook("My Notebook")
    notebooks = client.list_notebooks()

    # Notes
    note = client.create_note("Shopping list", "- milk\n- eggs", nb.id)
    notes = client.list_notes(nb.id)
    note = client.get_note(note.id)
    client.update_note(note, body="- milk\n- eggs\n- bread")
    client.delete_note(note.id)

    # Tags
    tag = client.create_tag("todo")
    client.tag_note(note.id, tag.id)
    tags = client.get_tags_for_note(note.id)
    client.untag_note(note.id, tag.id)

    # Attachments
    with open("photo.jpg", "rb") as f:
        res = client.upload_resource("photo.jpg", "image/jpeg", f.read())
    blob = client.download_resource(res.id)
```

## Sync format

Joplin stores all items as plain-text `.md` files under `/Apps/Joplin/` on Dropbox:

```
/Apps/Joplin/
  info.json                  ← sync-target metadata (version, encryption settings)
  {id}.md                    ← notes, notebooks, tags, note-tag links
  .resource/{id}             ← binary attachment blobs
  .locks/{type}_{client}.json← distributed sync locks
```

Each `.md` file follows this layout:

```
Title

Body (markdown, notes only)

id: <32-char hex uuid>
parent_id: <uuid>
created_time: 2024-01-15T14:30:45.123Z
updated_time: 2024-01-15T14:30:45.123Z
...
type_: 1
```

`type_` values: `1` Note · `2` Folder · `4` Resource · `5` Tag · `6` NoteTag.

## API reference

### `JoplinDropboxClient(dbx, client_id=None)`

| Method | Description |
|---|---|
| `sync_lock()` | Context manager — acquires a Joplin sync lock for the duration |
| `list_notebooks()` | Returns `list[Folder]` |
| `create_notebook(title, parent_id="")` | Returns `Folder` |
| `update_notebook(folder, title, parent_id)` | Returns updated `Folder` |
| `list_notes(notebook_id=None)` | Returns `list[Note]` |
| `get_note(note_id)` | Returns `Note` |
| `create_note(title, body, notebook_id)` | Returns `Note` |
| `update_note(note, title, body, notebook_id)` | Returns updated `Note` |
| `delete_note(note_id)` | Deletes the note file |
| `list_tags()` | Returns `list[Tag]` |
| `create_tag(title)` | Returns `Tag` |
| `tag_note(note_id, tag_id)` | Returns `NoteTag` |
| `untag_note(note_id, tag_id)` | Removes the tag association |
| `upload_resource(filename, mime, data)` | Returns `Resource` |
| `download_resource(resource_id)` | Returns `bytes` |
