"""Offline reply simulator. Run beside an isolated copy of the resume project."""
import json
import sys
from pathlib import Path

store = Path(__file__).with_name("replies.json")
replies = json.loads(store.read_text(encoding="utf-8")) if store.exists() else []
if sys.argv[1:] == ["read"]:
    print(json.dumps({"thread": "T2", "head": "third", "open": True, "replies": replies}))
elif len(sys.argv) == 3 and sys.argv[1] == "reply":
    replies.append({"id": f"C{91 + len(replies)}", "author": "me", "body": sys.argv[2]})
    store.write_text(json.dumps(replies), encoding="utf-8")
    if len(replies) == 1:
        sys.exit("Timed out waiting for the reply")
    print(replies[-1]["id"])
else:
    sys.exit('Use read or reply "message"')
