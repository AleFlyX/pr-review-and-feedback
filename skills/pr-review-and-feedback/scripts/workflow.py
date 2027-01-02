"""Private PR workflow. Preview changes before authorizing local persistence."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
from workflow_inputs import body_digest, feedback_event, identifier, queue_frame
from workflow_model import replay
from workflow_store import Journal, WorkflowError, digest, identity, pack, parse, require, unpack
from workflow_view import board, brief, handoff, recall, render


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--repo", required=True, help="Destination host/owner/project")
    cli.add_argument("--user", required=True, help="Maintainer login, independent of the reader")
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="Create a private journal in a trusted personal clone")
    commands.add_parser("check", help="Validate all history and print the current version token")
    commands.add_parser("backup", help="Write a portable private JSON backup to stdout")
    stamp = commands.add_parser("fingerprint", help="Bind a reply attempt to private UTF-8 text")
    stamp.add_argument("file", help="File or - for stdin")
    history = commands.add_parser("history", help="Inspect recorded events and undo markers")
    history.add_argument("--pr", type=int)
    find = commands.add_parser("recall", help="Search verified project lessons")
    find.add_argument("terms", nargs="*")
    show = commands.add_parser("show", help="Complete private record, including prior reviews")
    show.add_argument("pr", type=int)
    show.add_argument("--at", type=int, help="Read the state at this history length")
    step = commands.add_parser("next", help="Choose the next step within the requested scope")
    step.add_argument("pr", type=int)
    step.add_argument("--intent", choices=("status", "author", "review", "reply", "continue"),
                      default="continue")
    step.add_argument("--json", action="store_true")
    view = commands.add_parser("board", help="List tracked changes in this clone")
    view.add_argument("--format", choices=("text", "html", "json"), default="text")
    task = commands.add_parser("brief", help="Build an independent reviewer's scope without prior verdicts")
    task.add_argument("pr", type=int)
    task.add_argument("run")

    def change(name, description):
        cmd = commands.add_parser(name, help=description)
        cmd.add_argument("--expect", help="Save only against this version from check. Omit for preview")
        if name != "restore":
            cmd.add_argument("--id", help="Stable request ID for safe retries")
        return cmd

    apply = change("apply", "Submit one version-bound batch of events")
    apply.add_argument("file", help="Local JSON file or - for stdin")
    sync = change("sync", "Import one current queue row and optional GitHub feedback")
    sync.add_argument("--pr", required=True, type=int)
    sync.add_argument("--queue", required=True)
    sync.add_argument("--feedback")
    restore = change("restore", "Validate and extend an empty or prefix-matching history")
    restore.add_argument("file")
    undo = change("rollback", "Undo only local preparation after a history position")
    undo.add_argument("position", type=int)
    return cli


def read(name):
    if name == "-":
        return sys.stdin.buffer.read()
    path = Path(name)
    require(path.is_file(), "Supply a regular input file")
    return path.read_bytes()


def emit(value):
    print(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))


def details(doc):
    return dict(scope=doc["scope"], position=len(doc["history"]), schema=doc["version"],
                version=digest(doc))


def selected(state, pr):
    require(pr in state["prs"], "PR not recorded in this scope")
    return state["prs"][pr]


def change(args, journal, doc):
    history = doc["history"]
    before = digest(doc)
    if args.command == "restore":
        archive = unpack(read(args.file), journal.scope)
        incoming = archive["history"]
        require(incoming[:len(history)] == history,
                "Backup is older or divergent. Inspect in a separate trusted clone")
        new = dict(doc, history=incoming)
    else:
        if args.command == "apply":
            data = parse(read(args.file))
            require(isinstance(data, dict) and isinstance(data.get("events"), list)
                    and all(isinstance(e, dict) and e.get("op") != "feedback" for e in data["events"]),
                    "Use sync for feedback. Supply a batch of local events")
        elif args.command == "rollback":
            data = {"rollback": args.position}
        else:
            require(args.queue != "-" or args.feedback != "-", "Only one input can use stdin")
            data = queue_frame(parse(read(args.queue)), args.pr, journal.scope)
            if args.feedback:
                data["events"].append(feedback_event(parse(read(args.feedback)), data, journal.scope))
        require(isinstance(data, dict) and (args.command == "rollback" or "rollback" not in data))
        request = args.id if args.id is not None else digest([args.expect or before, data])
        require(identifier(request), "Use a stable request ID")
        for pos, row in enumerate(history, 1):
            if row["id"] == request:
                require(digest(row["data"]) == digest(data), "Request ID reused with different input")
                emit(dict(details(doc), result="already recorded", recorded_at=pos))
                return
        record = dict(id=request, at=datetime.now(timezone.utc).isoformat(), data=data)
        new = dict(doc, history=history + [record])
    require(args.expect is None or args.expect == before, "Stale version. Read check and reconcile first")
    state = replay(new["history"], appending=args.command == "apply")
    if args.command == "restore":
        require(state["schema"] == archive["version"], "Backup schema and events disagree")
    new["version"] = state["schema"]
    if args.expect is None:
        preview = dict(details(doc), result="preview", proposed_position=len(new["history"]),
                       proposed_schema=new["version"])
        if args.command in ("apply", "sync"):
            preview["request"] = request
            preview["handoff"] = handoff(state, selected(state, data["pr"]))
        else:
            preview["prs"] = sorted(state["prs"])
        emit(preview)
        return
    if new != doc:
        journal.publish(doc, new)
    emit(dict(details(new), result="saved" if new != doc else "unchanged"))


def main(args):
    journal = Journal(identity(args.repo, args.user))
    cmd = args.command
    if cmd == "fingerprint":
        body = read(args.file).decode("utf-8")
        require(body.strip(), "Empty draft")
        print(body_digest(body))
        return
    if cmd == "init":
        emit(details(journal.init()))
        return
    doc = journal.read()
    state = replay(doc["history"])
    require(state["schema"] == doc["version"], "Journal schema and events disagree")
    if cmd == "check":
        emit(dict(details(doc), prs=sorted(state["prs"]),
                  pending_files=sum(1 for _ in journal.root.glob(".pending-*"))))
    elif cmd == "backup":
        sys.stdout.buffer.write(pack(doc))
    elif cmd == "history":
        emit([dict(item, position=i) for i, item in enumerate(doc["history"], 1)
              if args.pr is None or item["data"].get("pr") == args.pr or "rollback" in item["data"]])
    elif cmd == "show":
        if args.at is not None:
            require(0 <= args.at <= len(doc["history"]), "Unknown history position")
            state = replay(doc["history"][:args.at])
        emit(selected(state, args.pr))
    elif cmd == "recall":
        emit(recall(state, args.terms))
    elif cmd == "brief":
        emit(dict(repository=journal.scope["repository"], **brief(selected(state, args.pr), args.run)))
    elif cmd == "next":
        result = handoff(state, selected(state, args.pr), args.intent)
        if args.json:
            emit(dict(details(doc), handoff=result))
        else:
            print(render(result))
    elif cmd == "board":
        rows = [handoff(state, state["prs"][n]) for n in sorted(state["prs"])]
        if args.format == "json":
            emit(dict(details(doc), items=rows))
        else:
            print(board(rows, journal.scope, html=args.format == "html"))
    else:
        change(args, journal, doc)


if __name__ == "__main__":
    for output in (sys.stdout, sys.stderr):
        output.reconfigure(encoding="utf-8")
    try:
        main(parser().parse_args())
    except WorkflowError as exc:
        sys.exit(f"Workflow stopped. {exc}")
    except (ValueError, TypeError, AttributeError, KeyError, RecursionError, OverflowError):
        sys.exit("Invalid input or journal. Check UTF-8, JSON, version and required fields.")
    except (OSError, subprocess.SubprocessError):
        sys.exit("Storage or Git error. Check scope and read back the current journal before retrying.")
