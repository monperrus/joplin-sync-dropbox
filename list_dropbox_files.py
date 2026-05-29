#!/usr/bin/env python3
"""List all files in a Dropbox account using OAuth2 + PKCE."""

import json
import sys
from pathlib import Path

import dropbox
from dropbox.oauth import DropboxOAuth2FlowNoRedirect

TOKEN_FILE = Path(__file__).parent / ".dropbox_tokens.json"


def load_tokens():
    if TOKEN_FILE.exists():
        return json.loads(TOKEN_FILE.read_text())
    return {}


def save_tokens(tokens: dict):
    TOKEN_FILE.write_text(json.dumps(tokens, indent=2))
    TOKEN_FILE.chmod(0o600)


def authenticate(app_key: str) -> dropbox.Dropbox:
    tokens = load_tokens()

    if tokens.get("refresh_token"):
        return dropbox.Dropbox(
            oauth2_refresh_token=tokens["refresh_token"],
            app_key=app_key,
        )

    flow = DropboxOAuth2FlowNoRedirect(
        consumer_key=app_key,
        use_pkce=True,
        token_access_type="offline",
    )

    auth_url = flow.start()
    print("1. Go to this URL and authorize the app:")
    print(f"   {auth_url}")
    print("2. Click 'Allow', then copy the authorization code shown.")
    auth_code = input("Enter the authorization code: ").strip()

    result = flow.finish(auth_code)
    save_tokens({"refresh_token": result.refresh_token})
    print("Tokens saved. Future runs will authenticate automatically.\n")

    return dropbox.Dropbox(
        oauth2_refresh_token=result.refresh_token,
        app_key=app_key,
    )


def list_all_files(dbx: dropbox.Dropbox):
    print("Listing all files...\n")
    result = dbx.files_list_folder("", recursive=True)

    entries = list(result.entries)
    while result.has_more:
        result = dbx.files_list_folder_continue(result.cursor)
        entries.extend(result.entries)

    files = [e for e in entries if isinstance(e, dropbox.files.FileMetadata)]
    folders = [e for e in entries if isinstance(e, dropbox.files.FolderMetadata)]

    for folder in sorted(folders, key=lambda f: f.path_lower):
        print(f"[DIR]  {folder.path_display}")

    for f in sorted(files, key=lambda f: f.path_lower):
        size_kb = f.size / 1024
        print(f"[FILE] {f.path_display}  ({size_kb:.1f} KB)")

    print(f"\nTotal: {len(folders)} folders, {len(files)} files")


def main():
    if len(sys.argv) < 2:
        print("Usage: python list_dropbox_files.py <APP_KEY>")
        print()
        print("Get your APP_KEY at https://www.dropbox.com/developers/apps")
        print("  1. Create a new app (Scoped access, Full Dropbox)")
        print("  2. Copy the 'App key' from the Settings tab")
        sys.exit(1)

    app_key = sys.argv[1]

    dbx = authenticate(app_key)

    # Verify connection
    account = dbx.users_get_current_account()
    print(f"Authenticated as: {account.name.display_name} ({account.email})\n")

    list_all_files(dbx)


if __name__ == "__main__":
    main()
