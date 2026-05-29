# Changelog

## 0.1.0 (2026-05-29)

Initial release.

- `JoplinDropboxClient` with full CRUD for notes, notebooks, tags, and attachments
- Fully backward-compatible with Joplin's Dropbox sync format (file layout, metadata fields, timestamp encoding, lock protocol)
- OAuth2 + PKCE authentication flow via the Dropbox SDK
