"""Quick local unit tests for serializer (no Dropbox needed)."""
import sys
sys.path.insert(0, ".")

from joplin_sync.models import Note, Folder, Tag, NoteTag
from joplin_sync.serializer import serialize, deserialize


def check(condition, label):
    status = "OK" if condition else "FAIL"
    print(f"  [{status}] {label}")
    if not condition:
        raise AssertionError(label)


def test_note_roundtrip():
    print("Test: note round-trip")
    n = Note(
        id="abc123" * 5 + "ab",
        title="Hello World",
        body="This is the **body**.\n\nWith multiple paragraphs.",
        parent_id="def456" * 5 + "de",
        created_time=1700000000000,
        updated_time=1700000001000,
    )
    text = serialize(n)
    check(text.startswith("Hello World"), "title is first line")
    check("type_: 1" in text, "type_ = 1 for Note")
    check("This is the **body**" in text, "body is present")

    n2 = deserialize(text)
    check(isinstance(n2, Note), "deserializes to Note")
    check(n2.title == "Hello World", "title preserved")
    check(n2.body == n.body, "body preserved")
    check(n2.parent_id == n.parent_id, "parent_id preserved")
    check(n2.created_time == 1700000000000, "created_time preserved")
    check(n2.type_ == 1, "type_ correct")


def test_folder_roundtrip():
    print("Test: folder round-trip")
    f = Folder(title="My Notebook", created_time=1700000000000)
    text = serialize(f)
    check("type_: 2" in text, "type_ = 2 for Folder")
    check("body" not in text.split("\n")[2], "no body field in folder")

    f2 = deserialize(text)
    check(isinstance(f2, Folder), "deserializes to Folder")
    check(f2.title == "My Notebook", "title preserved")


def test_tag_roundtrip():
    print("Test: tag round-trip")
    t = Tag(title="python", created_time=1700000000000)
    text = serialize(t)
    t2 = deserialize(text)
    check(isinstance(t2, Tag), "deserializes to Tag")
    check(t2.title == "python", "title preserved")
    check(t2.type_ == 5, "type_ = 5")


def test_notetag_roundtrip():
    print("Test: notetag round-trip")
    nt = NoteTag(note_id="n" * 32, tag_id="t" * 32)
    text = serialize(nt)
    nt2 = deserialize(text)
    check(isinstance(nt2, NoteTag), "deserializes to NoteTag")
    check(nt2.note_id == "n" * 32, "note_id preserved")
    check(nt2.type_ == 6, "type_ = 6")


def test_body_with_colons():
    print("Test: body containing colon lines (shouldn't be mistaken for metadata)")
    n = Note(title="Colons", body="key: value\nanother: line\nno colon here")
    text = serialize(n)
    n2 = deserialize(text)
    check(n2.body == n.body, "body with colons preserved")


def test_newline_escape_in_metadata():
    print("Test: newline in metadata string field is escaped")
    n = Note(title="Test", body="body", author="line1\nline2")
    text = serialize(n)
    check("\\n" in text, "newline escaped in metadata")
    n2 = deserialize(text)
    check(n2.author == "line1\nline2", "newline unescaped after deserialize")


if __name__ == "__main__":
    tests = [
        test_note_roundtrip,
        test_folder_roundtrip,
        test_tag_roundtrip,
        test_notetag_roundtrip,
        test_body_with_colons,
        test_newline_escape_in_metadata,
    ]
    failed = 0
    for t in tests:
        try:
            t()
        except AssertionError as e:
            print(f"  FAILED: {e}")
            failed += 1
    print(f"\n{len(tests) - failed}/{len(tests)} tests passed")
    sys.exit(1 if failed else 0)
