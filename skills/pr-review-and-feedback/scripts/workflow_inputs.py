"""Reduce queue and feedback exports to scoped observations. Never persist bodies."""

from datetime import datetime
import re

from workflow_store import WorkflowError, digest, require


def string(value):
    return (isinstance(value, str) and bool(value.strip()) and len(value) <= 4096
            and all(c.isprintable() for c in value))


def identifier(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.:-]{0,199}", value))


def strings(value):
    return isinstance(value, list) and all(string(x) for x in value) and len(set(value)) == len(value)


def oid(value):
    return isinstance(value, str) and bool(re.fullmatch("[a-f0-9]{40}([a-f0-9]{24})?", value))


def body_digest(text):
    return digest(text.replace("\r\n", "\n").strip())


def timestamp(value):
    require(string(value) and "T" in value, "Supply a timestamp with UTC offset")
    try:
        result = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    except ValueError:
        raise WorkflowError("Invalid capture time") from None
    require(result.tzinfo is not None, "Missing UTC offset")
    return result


def keys(row, required, optional=""):
    required = set(required.split())
    require(isinstance(row, dict) and required <= row.keys() <= required | set(optional.split()),
            "Unexpected or missing fields. Check the event reference")


def validate_frame(frame):
    keys(frame, "pr head base tip events")
    require(type(frame["pr"]) is int and frame["pr"] > 0 and string(frame["base"])
            and oid(frame["head"]) and oid(frame["tip"])
            and isinstance(frame["events"], list) and frame["events"],
            "Expected a PR number, exact head, base name, tip and nonempty events")


def queue_frame(data, number, scope):
    keys(data, "repository target viewer maintainer scope captured_at complete items")
    require(data["repository"] == scope["repository"] and data["maintainer"] == scope["user"]
            and string(data["viewer"]) and string(data["scope"]) and type(data["complete"]) is bool
            and isinstance(data["items"], list), "Queue scope or identity mismatch")
    timestamp(data["captured_at"])
    found = []
    for row in data["items"]:
        require(isinstance(row, dict))
        if row.get("kind") == "pr" and row.get("number") == number:
            require(type(row["number"]) is int and "id" not in row)
            found.append(row)
    require(len(found) == 1, "Select one visible numbered PR. Absence cannot prove closure")
    item = found[0]
    require(data["target"] in ("*", item.get("base")) and string(item.get("state")),
            "Check target filter and PR state")
    observation = dict(op="observe", state=item["state"].lower(), at=data["captured_at"],
                       complete=data["complete"], viewer=data["viewer"], filters=data["scope"])
    for key in ("author", "reviewers", "teams", "assignees", "ci", "ci_revision", "draft", "review", "merge"):
        if item.get(key) is not None:
            observation[key] = item[key]
    frame = dict(pr=number, head=item.get("head"), base=item.get("base"),
                 tip=item.get("base_tip"), events=[observation])
    validate_frame(frame)
    return frame


def feedback_event(data, frame, scope):
    metadata = {}
    if isinstance(data, dict) and "readback" in data:
        keys(data, "readback feedback")
        metadata["readback"] = data["readback"]
        data = data["feedback"]
    keys(data, "pullRequest comments reviews reviewThreads")
    pr = data["pullRequest"]
    require(isinstance(pr, dict) and isinstance(pr.get("baseRepository"), dict))
    repo = scope["repository"]
    require(identifier(pr.get("id")) and type(pr.get("number")) is int
            and pr["number"] == frame["pr"]
            and pr.get("url", "").lower() == f"https://{repo.lower()}/pull/{frame['pr']}"
            and pr["baseRepository"].get("nameWithOwner", "").lower() == repo.split("/", 1)[1].lower(),
            "Feedback host, destination or PR mismatch")
    require(pr.get("headRefOid") == frame["head"] and pr.get("baseRefName") == frame["base"]
            and pr.get("baseRefOid") == frame["tip"]
            and pr.get("state") == frame["events"][0]["state"].upper(),
            "Feedback head, target or state differs from the queue. Refresh before combining")
    sources = {}
    ids = {pr["id"]}

    def register(row):
        require(isinstance(row, dict) and identifier(row.get("id")) and row["id"] not in ids,
                "Duplicate or invalid feedback ID")
        ids.add(row["id"])
        return row["id"]

    def comments(rows, kind, thread=None):
        require(isinstance(rows, list))
        for row in rows:
            key = register(row)
            author = row.get("author")
            require(author is None or isinstance(author, dict) and string(author.get("login")))
            require(isinstance(row.get("body"), str) and string(row.get("updatedAt")))
            timestamp(row["updatedAt"])
            if row.get("createdAt") is not None:
                require(timestamp(row["createdAt"]) <= timestamp(row["updatedAt"]))
            source = dict(kind=kind, thread=thread, at=row["updatedAt"],
                          created=row.get("createdAt"),
                          author=author["login"] if author else None,
                          body_digest=body_digest(row["body"]),
                          fingerprint=digest([row["body"], row.get("state"), row.get("commit")]))
            if kind == "inline":
                reply = row.get("replyTo")
                require(reply is None or isinstance(reply, dict) and identifier(reply.get("id")))
                source["reply_to"] = reply and reply["id"]
            sources[key] = source

    comments(data["comments"], "conversation")
    comments(data["reviews"], "review")
    require(isinstance(data["reviewThreads"], list))
    threads = {}
    for row in data["reviewThreads"]:
        key = register(row)
        require(type(row.get("isResolved")) is bool and type(row.get("isOutdated")) is bool)
        threads[key] = {"resolved": row["isResolved"], "outdated": row["isOutdated"]}
        comments(row.get("comments"), "inline", key)
    author = pr.get("author")
    require(author is None or isinstance(author, dict) and string(author.get("login")))
    return dict(op="feedback", node=pr["id"], sources=sources, threads=threads,
                author=author and author["login"], updated=pr.get("updatedAt"), **metadata)
