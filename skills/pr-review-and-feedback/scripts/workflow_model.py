"""Deterministic replay. Events assert observed facts, never perform remote actions."""

from copy import deepcopy

from workflow_inputs import body_digest, identifier, keys, oid, string, strings, timestamp, validate_frame
from workflow_store import WorkflowError, require


def check(row, fields, optional=""):
    keys(row, "op " + fields, optional)
    require(all(string(row[k]) for k in fields.split()), "Expected nonempty single-line evidence")


def ids(values, *, empty=False):
    require(strings(values) and (empty or values) and all(identifier(x) for x in values),
            "Expected unique identifiers")


def version(frame):
    return {key: frame[key] for key in ("head", "base", "tip")}


def empty_pr(number):
    return dict(pr=number, generation=0, findings={}, decisions={}, sources={}, threads={},
                runs={}, rounds=[], drafts={}, checks={}, plan=None, implementation=None, implementers=[],
                gates=None, node=None, author=None, feedback_current=False, imports=0, changes={}, notes=[])


def invalidate(p):
    # A return to an earlier SHA is another observation, not automatic approval.
    p["generation"] += 1
    p["gates"] = None
    for run in p["runs"].values():
        if run["status"] == "running":
            run["status"] = "superseded"


def bind_author(p, author):
    if author is not None:
        require(string(author) and (not p["author"] or p["author"].casefold() == author.casefold()),
                "PR author changed. Verify the recorded identity")
        if not p["author"]:
            invalidate(p)
        p["author"] = author


def actor(login):
    return (login or "").strip().lstrip("@").casefold()


def destination(source, key, record):
    if source["thread"]:
        return (source["thread"] == record["thread"]
                and record.get("reply_to") == (source.get("reply_to") or key))
    return record["kind"] == "conversation"


def observe(p, event, frame):
    check(event, "state at", "author complete viewer filters draft ci ci_revision reviewers teams assignees review merge")
    bind_author(p, event.get("author"))
    require(event["state"] in ("open", "closed", "merged"), "Unknown PR state")
    for key in ("complete", "draft"):
        require(key not in event or type(event[key]) is bool)
    for key in ("reviewers", "teams", "assignees"):
        require(key not in event or strings(event[key]))
    for key in ("ci", "viewer", "filters", "review", "merge"):
        require(key not in event or string(event[key]))
    require("ci_revision" not in event or oid(event["ci_revision"]))
    stamp = timestamp(event["at"])
    prior = p.get("observation")
    if prior:
        require(p["state"] != "merged" or event["state"] == "merged",
                "A merged PR cannot reopen")
        old = timestamp(prior["at"])
        require(stamp > old or (stamp == old and prior == event and version(p) == version(frame)),
                "Stale or conflicting observation")
        if stamp == old:
            return
    if not prior or version(p) != version(frame) or p["state"] != event["state"]:
        invalidate(p)
        if event["state"] == "open":
            for source in p["sources"].values():
                source["disposition"] = "unread"
    p.update(version(frame))
    p.update(state=event["state"], observation=event, feedback_current=False, gates=None, readback=None)


def import_sources(p, event, recorded):
    keys(event, "op node author sources threads updated", "readback")
    if "readback" in event:
        readback = event["readback"]
        keys(readback, "viewer started_at")
        started = timestamp(readback["started_at"])
        require(string(readback["viewer"]) and actor(readback["viewer"])
                and started <= timestamp(recorded)
                and ("last_read" not in p or started >= timestamp(p["last_read"])),
                "Check the feedback reader, capture order and clock")
        p["last_read"] = readback["started_at"]
    # Never carry a reader or a capture time across a plain import.
    p["readback"] = event.get("readback")
    bind_author(p, event["author"])
    p["imports"] += 1
    stamp = timestamp(event["updated"])
    require("feedback_at" not in p or stamp >= timestamp(p["feedback_at"]),
            "Feedback predates the last import")
    require(identifier(event["node"]) and p["node"] in (None, event["node"]),
            "PR node changed. Check the destination")
    rows, threads = event["sources"], event["threads"]
    require(isinstance(rows, dict) and isinstance(threads, dict)
            and not rows.keys() & threads.keys() and event["node"] not in rows
            and event["node"] not in threads and not rows.keys() & p["threads"].keys()
            and not threads.keys() & p["sources"].keys())
    for key, thread in threads.items():
        keys(thread, "resolved outdated")
        require(identifier(key) and all(type(v) is bool for v in thread.values()))
    previous = p["sources"]
    visible = {key for key, value in previous.items() if value["visible"]}
    changed, added = [], []
    missing = sorted(previous.keys() - rows.keys())
    for key, source in rows.items():
        keys(source, "kind author thread at created fingerprint body_digest", "reply_to")
        require(identifier(key) and source["kind"] in ("inline", "conversation", "review")
                and (source["author"] is None or string(source["author"]))
                and all(oid(source[k]) and len(source[k]) == 64 for k in ("fingerprint", "body_digest")))
        thread = source["thread"]
        require((source["kind"] == "inline" and identifier(thread) and thread in threads)
                or (source["kind"] != "inline" and thread is None))
        reply = source.get("reply_to")
        require(reply is None or identifier(reply) and reply != key)
        if reply in rows:
            require(thread and isinstance(rows[reply], dict) and rows[reply].get("thread") == thread)
            require(not rows[reply].get("reply_to"), "Replies must point to the thread root")
        stamp = timestamp(source["at"])
        require(source["created"] is None or timestamp(source["created"]) <= stamp)
        old = previous.get(key)
        if old:
            require(old["thread"] == thread and old["kind"] == source["kind"]
                    and old["created"] == source["created"]
                    and timestamp(old["at"]) <= stamp, "Source moved or went backwards")
            if any(old.get(k) != source.get(k) for k in ("author", "fingerprint", "reply_to")):
                changed.append(key)
            else:
                if not old["visible"]:
                    old["disposition"] = "unread"
                old.update(source, visible=True)
                continue
        else:
            added.append(key)
        previous[key] = dict(source, visible=True, disposition="unread",
                             first_seen=old["first_seen"] if old else p["imports"],
                             edition=old["edition"] + 1 if old else 1)
    for key in missing:
        if previous[key]["visible"]:
            previous[key]["disposition"] = "unread"
        previous[key]["visible"] = False
    reopened = {key for key, thread in p["threads"].items()
                if thread["resolved"] and not threads.get(key, {}).get("resolved")}
    for source in previous.values():
        if source["thread"] in reopened:
            source["disposition"] = "unread"
    lost = set(changed) | (visible - rows.keys())
    for draft in p["drafts"].values():
        if previous[draft["source"]]["thread"] in reopened:
            draft.pop("resolution", None)
        if draft["status"] == "uncertain":
            for key in added:
                candidate = previous[key]
                if (candidate["created"] is not None
                        and timestamp(candidate["created"]) >= timestamp(draft["attempted_at"]).replace(microsecond=0)
                        and actor(candidate["author"]) == actor(draft["sender"])
                        and candidate["body_digest"] == draft["intended"]
                        and destination(previous[draft["source"]], draft["source"], candidate)):
                    draft["candidates"].append(key)
        if draft.get("remote") in lost and draft["status"] == "sent":
            draft["recheck"] = True
            previous[draft["source"]]["disposition"] = "unread"
        if "last_read" in p and draft["status"] == "lost" and draft["remote"] in rows:
            # A transient visibility gap can hide a delivery that later returns.
            if rows[draft["remote"]]["body_digest"] == draft["intended"]:
                draft.update(status="sent", recheck=True)
                previous[draft["source"]]["disposition"] = "unread"
        if draft["status"] in ("sent", "uncertain"):
            for remote in draft["candidates"]:
                if remote in rows and rows[remote]["body_digest"] == draft["intended"]:
                    draft.setdefault("seen_at", {})[remote] = recorded
    altered = sorted(key for key in threads.keys() & p["threads"].keys()
                     if threads[key] != p["threads"][key])
    if p["state"] == "open" and (
            visible != rows.keys() or changed or altered or threads.keys() != p["threads"].keys()):
        invalidate(p)
    p.update(node=event["node"],
             threads=threads, feedback_current=True, feedback_at=event["updated"],
             changes=dict(edited=sorted(changed), added=sorted(added), missing=missing,
                          thread_changes=altered))


def scope_ids(scope, p):
    if scope == ["*"]:
        return set(p["findings"])
    ids(scope)
    require(set(scope) <= p["findings"].keys(), "Unknown focused finding")
    return set(scope)


def record_review(p, e):
    keys(e, "op run reviewer scope independent evidence results verdict")
    run = e["run"]
    require(identifier(run) and string(e["reviewer"]) and string(e["evidence"])
            and type(e["independent"]) is bool and isinstance(e["results"], list))
    wanted = scope_ids(e["scope"], p)
    previous = p["runs"].get(run)
    require(previous and previous["status"] == "running" and previous["reviewer"] == e["reviewer"]
            and previous["scope"] == e["scope"], "Dispatch first. Check attempt, scope and revision")
    if e["independent"]:
        authors = [p["author"], *p["implementers"]]
        require(any(authors), "Verify authorship before recording an independent verdict")
        require(actor(e["reviewer"]) and all(actor(e["reviewer"]) != actor(a) for a in authors),
                "Implementation author cannot attest an independent review")
    for result in e["results"]:
        keys(result, "id status evidence")
        key = result["id"]
        require(identifier(key) and key in wanted and string(result["evidence"])
                and result["status"] in ("open", "partial", "fixed", "withdrawn", "unknown"),
                "Check result IDs, verdicts and evidence")
        wanted.remove(key)
        p["findings"][key].update(result, generation=p["generation"], run=run,
                                  independent=e["independent"])
    require(not wanted, "Account for every finding in this review scope")
    require(e["verdict"] in ("approve", "changes", "comment", "unknown"))
    if e["verdict"] == "approve":
        require(not any(p["findings"][r["id"]]["blocking"]
                        and r["status"] not in ("fixed", "withdrawn") for r in e["results"]),
                "An unresolved blocker conflicts with approval")
    previous["status"] = "finished"
    p["full_required"] = e["scope"] != ["*"]
    p["rounds"].append(dict(e, generation=p["generation"], **version(p)))
    p["gates"] = None


def check_new_delivery(state, frame):
    """Guard new negative claims without invalidating pre-readback journal history."""
    for event in frame["events"]:
        if not (event.get("op") == "unsent" or
                event.get("op") == "reconcile" and event.get("outcome") == "lost"):
            continue
        p = state["prs"].get(frame["pr"])
        draft = p and p["drafts"].get(event.get("id"))
        proof = p and p.get("readback")
        require(draft and draft.get("sender") and p["feedback_current"] and proof
                and actor(proof["viewer"]) == actor(draft["sender"])
                and timestamp(proof["started_at"]) > timestamp(draft["attempted_at"]),
                "Keep delivery uncertain. Sync a fresh --readback export as the sender")
        source = p["sources"][draft["source"]]
        root = source.get("reply_to") or draft["source"]
        require(root == draft["root"] and source["visible"] and p["sources"].get(root, {}).get("visible")
                and p["sources"][root]["thread"] == source["thread"],
                "Original discussion is missing. Recheck visibility before retrying")
        if event["op"] == "reconcile":
            remote = draft.get("remote") or event.get("remote")
            seen = draft.get("seen_at", {}).get(remote)
            require(seen and timestamp(proof["started_at"]) > timestamp(seen),
                    "Read back after the last observed matching reply")
        used = {other["remote"] for other in p["drafts"].values()
                if other is not draft and other["status"] == "sent"}
        require(not any(k not in used and row["visible"]
                        and row["first_seen"] > draft["attempted_after"]
                        and (not row["author"] or actor(row["author"]) == actor(draft["sender"]))
                        and row["body_digest"] == draft["intended"]
                        and destination(source, draft["source"], row)
                        for k, row in p["sources"].items()),
                "A matching reply is still visible. Reconcile it before any retry")


def delivery(p, e, recorded):
    op, key = e["op"], e.get("id")
    require(identifier(key))
    drafts = p["drafts"]
    if op == "draft":
        check(e, "id source summary", "by")
        require("by" not in e or string(e["by"]) and actor(e["by"]))
        source = e["source"]
        require(key not in drafts and identifier(source) and source in p["sources"],
                "Select a known feedback source and a new draft ID")
        current = p["sources"][source]
        require(p["feedback_current"] and current["visible"] and current["disposition"] != "answered",
                "Refresh this discussion and check prior delivery")
        require(not any(d["source"] == source and (
            d["status"] in ("pending", "uncertain") or d.get("recheck")
            or (d["edition"] == current["edition"] and d["status"] == "sent"
                and d["revision"] == version(p))
        ) for d in drafts.values()), "Reconcile the existing draft or delivery first")
        drafts[key] = dict(e, status="pending", edition=current["edition"],
                           generation=p["generation"], revision=version(p))
        current["disposition"] = "reply"
        return
    require(key in drafts, "Unknown draft")
    d = drafts[key]
    source = p["sources"][d["source"]]
    if op == "attempt":
        check(e, "id by body_digest")
        require(actor(e["by"]) and ("by" not in d or actor(e["by"]) == actor(d["by"])),
                "Use the intended speaker")
        require(oid(e["body_digest"]) and len(e["body_digest"]) == 64
                and e["body_digest"] != body_digest(""), "Fingerprint the intended reply first")
        require(d["status"] == "pending" and p["state"] == "open" and p["feedback_current"]
                and source["visible"] and source["disposition"] == "reply" and d["edition"] == source["edition"]
                and d["generation"] == p["generation"], "Refresh or replace the stale draft")
        require(not any(x["source"] == d["source"] and x.get("recheck") for x in drafts.values()),
                "Reconcile previous delivery first")
        d.update(status="uncertain", attempted_after=p["imports"], attempted_at=recorded,
                 candidates=[], sender=e["by"], root=source.get("reply_to") or d["source"],
                 intended=e["body_digest"])
    elif op == "receipt":
        check(e, "id remote by evidence")
        require(identifier(e["remote"]) and d["status"] == "uncertain"
                and not any(x.get("remote") == e["remote"] for x in drafts.values()),
                "Check delivery attempt and duplicate receipt")
        remote = e["remote"]
        record = p["sources"].get(remote)
        require(p["feedback_current"] and remote in d["candidates"] and record["visible"]
                and actor(record["author"]) == actor(e["by"]) == actor(d["sender"])
                and record["body_digest"] == d["intended"]
                and destination(source, d["source"], record),
                "Sync the new reply and confirm its author and destination first")
        record["disposition"] = "noted"
        d.update(status="sent", remote=remote, by=e["by"], receipt=e["evidence"])
        if source["visible"] and d["edition"] == source["edition"] and d["revision"] == version(p):
            source["disposition"] = "answered"
    elif op == "reconcile":
        check(e, "id outcome evidence", "remote")
        if d["status"] == "uncertain":
            remote = e.get("remote")
            require(remote in d["candidates"] and not any(x.get("remote") == remote for x in drafts.values()),
                    "Identify a previously observed matching reply")
            reply = p["sources"][remote]
            require(not reply["visible"] or reply["body_digest"] != d["intended"],
                    "Use receipt for an unchanged reply")
            d.update(remote=remote, by=d["sender"], status="sent", recheck=True)
        else:
            require("remote" not in e)
        require(d.get("recheck") and p["feedback_current"] and e["outcome"] in ("confirmed", "lost"))
        reply = p["sources"][d["remote"]]
        if e["outcome"] == "confirmed":
            require(reply["visible"] and actor(reply["author"]) == actor(d["sender"])
                    and destination(source, d["source"], reply),
                    "Check the actual reply before confirming")
            d["seen_at"][d["remote"]] = recorded
        else:
            d.update(status="lost")
            d.pop("resolution", None)
            source["disposition"] = "unread"
        d.update(recheck=False, reconciliation=e["evidence"])
    elif op == "resolve":
        check(e, "id evidence")
        require(d["status"] == "sent" and not d.get("recheck")
                and "resolution" not in d and p["feedback_current"]
                and source["visible"] and d["edition"] == source["edition"]
                and d["revision"] == version(p) and p["threads"].get(source["thread"], {}).get("resolved"),
                "Read back the exact thread resolution separately")
        d["resolution"] = e["evidence"]
    else:
        check(e, "id evidence")
        require((op == "discard" and d["status"] == "pending")
                or (op == "unsent" and d["status"] == "uncertain"),
                "Only confirmed non-delivery can clear an uncertain attempt")
        if op == "unsent":
            used = {x["remote"] for x in drafts.values() if "remote" in x}
            require(p["feedback_current"] and p["imports"] > d["attempted_after"]
                    and timestamp(p["observation"]["at"]) > timestamp(d["attempted_at"])
                    and not set(d["candidates"]) - used
                    and not any(k not in used and s["first_seen"] > d["attempted_after"]
                                and actor(s["author"]) == actor(d["sender"])
                                and s["body_digest"] == d["intended"]
                                and destination(source, d["source"], s)
                                for k, s in p["sources"].items()),
                    "Refresh feedback and reconcile any matching delivery first")
        d.update(status="discarded", reason=e["evidence"])


def apply_event(state, p, e, recorded):
    require(isinstance(e, dict) and string(e.get("op")))
    op = e["op"]
    opened = p["state"] == "open"
    if op == "feedback":
        import_sources(p, e, recorded)
        if "readback" in e:
            state["schema"] = 2
    elif op == "note":
        check(e, "text")
        p["notes"].append(e["text"])
    elif op == "assess":
        check(e, "action reason", "sources")
        require(e["action"] in ("noted", "reply", "missing") and p["feedback_current"])
        ids(e.get("sources"))
        for key in e["sources"]:
            source = p["sources"].get(key)
            require(source and source["visible"] == (e["action"] != "missing")
                    and source["disposition"] != "answered",
                    "Check source visibility and prior answers")
            source.update(disposition=e["action"], reason=e["reason"])
    elif op in ("draft", "attempt", "receipt", "unsent", "discard", "resolve", "reconcile"):
        require(opened or op not in ("draft", "attempt"), "Retire stale author requests")
        delivery(p, e, recorded)
    elif op == "question":
        check(e, "id question owner")
        require(identifier(e["id"]) and e["id"] not in p["decisions"])
        p["decisions"][e["id"]] = dict(e)
        p["gates"] = None
    elif op == "decide":
        check(e, "id answer by evidence")
        item = p["decisions"].get(e["id"])
        require(item and "answer" not in item, "Unknown or already answered decision")
        require(item["owner"] == e["by"], "Confirm the designated decision owner")
        item.update(answer=e["answer"], by=e["by"], evidence=e["evidence"])
        invalidate(p)
    elif op == "verify":
        check(e, "item status evidence owner", "issue")
        require(not opened and (e["item"] == "goal" or e["item"] in p["findings"])
                and e["status"] in ("pass", "fail", "unknown")
                and ("issue" not in e or string(e["issue"])), "Verify on the actual target after closure")
        p["checks"][e["item"]] = dict(e, tip=p["tip"], generation=p["generation"])
    elif op in ("learn", "retire"):
        lesson(state, p, e)
    else:
        require(opened, "This action needs an open PR")
        work(p, e)
    if op in ("review", "verify"):
        superseded = ({e["item"]} if op == "verify" and e["status"] != "pass" else
                      {row["id"] for row in e.get("results", []) if row["status"] != "fixed"})
        for rule in state["lessons"].values():
            if rule["pr"] == p["pr"] and rule["item"] in superseded:
                rule.setdefault("retired", "Evidence contradicted by a later check")


def work(p, e):
    op = e["op"]
    if op == "plan":
        check(e, "goal research acceptance", "paths")
        require(strings(e.get("paths", [])))
        invalidate(p)
        p["implementation"] = None
        p["plan"] = dict(e, **version(p))
    elif op == "implement":
        check(e, "author change evidence", "fixes")
        require(p["plan"], "Record the goal, research and acceptance first")
        ids(e.get("fixes", []), empty=True)
        require(set(e.get("fixes", [])) <= p["findings"].keys())
        invalidate(p)
        p["implementation"] = dict(e, **version(p))
        if e["author"] not in p["implementers"]:
            p["implementers"].append(e["author"])
    elif op == "finding":
        check(e, "id problem check owner", "blocking sources")
        require(identifier(e["id"]) and e["id"] != "goal" and e["id"] not in p["findings"]
                and type(e.get("blocking")) is bool, "Use a new stable finding ID and blocking flag")
        ids(e.get("sources", []), empty=True)
        require(set(e.get("sources", [])) <= p["sources"].keys(), "Unknown source")
        p["findings"][e["id"]] = dict(e, status="open", generation=p["generation"])
        p["full_required"] = True
        p["gates"] = None
    elif op == "dispatch":
        check(e, "run reviewer", "scope retry_reason")
        require(identifier(e["run"]) and e["run"] not in p["runs"], "Use a fresh attempt ID")
        wanted = scope_ids(e.get("scope"), p)
        cancelled = 0
        for other in p["runs"].values():
            if (other["status"] == "cancelled" and other["generation"] == p["generation"]
                    and set(other["scope"]) == set(e["scope"])):
                cancelled += 1
            if other["status"] == "running":
                require(e["scope"] != ["*"] and other["scope"] != ["*"]
                        and wanted.isdisjoint(other["scope"]),
                        "Reconcile the active overlapping review first")
        require(("retry_reason" not in e and cancelled < 3) or string(e.get("retry_reason")),
                "Repeated cancellations. Record what changed before another attempt")
        p["runs"][e["run"]] = dict(e, status="running", generation=p["generation"])
        p["gates"] = None
    elif op == "cancel":
        check(e, "run reason")
        run = p["runs"].get(e["run"])
        require(run and run["status"] == "running", "No such active attempt")
        run.update(status="cancelled", reason=e["reason"])
    elif op == "review":
        record_review(p, e)
    elif op == "gates":
        check(e, "tested_head tested_tip evidence", "checks approvals mergeable discussions")
        require(e["tested_head"] == p["head"] and e["tested_tip"] == p["tip"],
                "Check the actual tested source and target")
        require(all(type(e.get(k)) is bool for k in ("checks", "approvals", "mergeable", "discussions")))
        p["gates"] = e
    else:
        raise WorkflowError("Unknown event. See workflow guide")


def lesson(state, p, e):
    library = state["lessons"]
    if e["op"] == "retire":
        check(e, "id reason")
        item = library.get(e["id"])
        require(item and item["pr"] == p["pr"] and "retired" not in item)
        item["retired"] = e["reason"]
        return
    check(e, "id item rule", "tags")
    require(identifier(e["id"]) and e["id"] not in library and strings(e.get("tags"))
            and e["tags"], "Use a new lesson ID with search tags")
    if p["state"] == "open":
        result = p["findings"].get(e["item"])
        require(result and result.get("independent"), "Independently verify the fix first")
        expected = "fixed"
    else:
        result = p["checks"].get(e["item"])
        expected = "pass"
    require(result and result["status"] == expected and result["generation"] == p["generation"],
            "Only extract a lesson from a verified outcome on this version")
    require(not any(l["rule"].casefold() == e["rule"].casefold() and "retired" not in l
                    for l in library.values()), "Duplicate active lesson")
    library[e["id"]] = dict(e, pr=p["pr"], evidence=result["evidence"], **version(p))


def apply_frame(state, frame, recorded):
    validate_frame(frame)
    n = frame["pr"]
    p = state["prs"].setdefault(n, empty_pr(n))
    events = frame["events"]
    require(isinstance(events[0], dict))
    if events[0].get("op") == "observe":
        observe(p, events[0], frame)
        events = events[1:]
    else:
        require(p.get("head") and version(p) == version(frame),
                "Observe the current PR first. Check the entire revision")
    for e in events:
        apply_event(state, p, e, recorded)


def replay(history, *, appending=False):
    state = {"prs": {}, "lessons": {}, "schema": 1}
    seen = set()
    points = {row["data"]["rollback"] for row in history
              if isinstance(row, dict) and isinstance(row.get("data"), dict)
              and type(row["data"].get("rollback")) is int}
    saved = {}
    for index, row in enumerate(history):
        if index in points:
            saved[index] = deepcopy(state)
        keys(row, "id at data")
        require(identifier(row["id"]) and row["id"] not in seen, "Duplicate request ID")
        seen.add(row["id"])
        timestamp(row["at"])
        data = row["data"]
        if isinstance(data, dict) and "rollback" in data:
            keys(data, "rollback")
            target = data["rollback"]
            require(type(target) is int and 0 <= target < index)
            # Undo is restricted to local preparation, never evidence of outside actions.
            require(all(set(item["data"]) == {"pr", "head", "base", "tip", "events"}
                        and all(e["op"] in ("plan", "draft", "assess", "discard")
                                for e in item["data"]["events"]) for item in history[target:index]),
                    "Rollback crosses evidence or a prior undo. Reconcile in a new record")
            state = saved.pop(target)
        else:
            # Legacy backups may contain negative claims without capture metadata.
            # New actions and all history after the first stamped read require it.
            if state["schema"] == 2 or appending and index == len(history) - 1:
                check_new_delivery(state, data)
            apply_frame(state, data, row["at"])
    return state
