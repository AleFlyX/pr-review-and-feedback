"""Build private, read-only handoffs. No remote calls or exported HTML dependencies."""

from html import escape
import re

from workflow_model import version
from workflow_store import require


def recall(state, terms, *, automatic=False):
    """Rank by exact tag, path component and text. Never treat matches as instructions."""
    tokens = {part.casefold() for text in terms for part in re.findall(r"[\w.-]+", text)
              if len(part) > 1} | {t.strip().casefold() for t in terms if t.strip()}
    matches = []
    for lesson in state["lessons"].values():
        if "retired" in lesson:
            continue
        tags = {t.casefold() for t in lesson["tags"]}
        text = " ".join([lesson["rule"], *lesson["tags"]]).casefold()
        score = sum(5 if t in tags else 1 if t in text else 0 for t in tokens)
        if score or (not terms and not automatic):
            matches.append((score, lesson))
    matches.sort(key=lambda item: (-item[0], item[1]["id"]))
    return [item for _, item in matches]


def current(p, entry):
    return bool(entry and entry["generation"] == p["generation"])


def brief(p, run):
    task = p["runs"].get(run)
    require(task and task["status"] == "running", "Select a live review attempt")
    plan = p["plan"] or {}
    scope = task["scope"]
    return dict(pr=p["pr"], run=run, reviewer=task["reviewer"], scope=scope, **version(p),
                goal=plan.get("goal"), acceptance=plan.get("acceptance"),
                decisions={key: {"question": d["question"], "answer": d["answer"]}
                           for key, d in p["decisions"].items() if "answer" in d},
                checks={key: f["check"] for key, f in p["findings"].items()
                        if scope == ["*"] or key in scope})


def pending(p):
    return [k for k, f in p["findings"].items()
            if not current(p, f) or f["status"] not in ("fixed", "withdrawn")]


def handoff(state, p, intent="continue"):
    last = next((r for r in reversed(p["rounds"]) if r["scope"] == ["*"]), None)
    result = dict(pr=p["pr"], author=p["author"], state=p["state"], **version(p),
                  observation=p["observation"])
    if intent == "status":
        return result
    todos = []

    def add(task, owner, items=(), stage="review"):
        todos.append(dict(task=task, stage=stage, owner=owner, items=list(items)))

    open_questions = [k for k, d in p["decisions"].items() if "answer" not in d]
    waiting = pending(p)
    blockers = [k for k in waiting if p["findings"][k]["blocking"]]
    active = [k for k, r in p["runs"].items() if r["status"] == "running"]
    unresolved = [k for k, d in p["drafts"].items() if d["status"] == "uncertain"]
    drafts = [k for k, d in p["drafts"].items() if d["status"] == "pending"]
    unread = [k for k, s in p["sources"].items() if s["disposition"] == "unread"]
    in_progress = {p["drafts"][k]["source"] for k in drafts + unresolved}
    requested = [k for k, s in p["sources"].items() if s["disposition"] == "reply"
                 and k not in in_progress]
    if unresolved:
        add("Read back uncertain delivery as the sender before any retry", "coordinator", unresolved, "delivery")
    recheck = [k for k, d in p["drafts"].items() if d.get("recheck")]
    if recheck:
        add("Reconcile the changed or missing reply without resending", "coordinator", recheck, "delivery")
    if open_questions:
        for key in open_questions:
            add("Obtain a decision", p["decisions"][key]["owner"], [key], "decision")
    if p["node"] and not p["feedback_current"]:
        add("Refresh feedback for this version", "coordinator", stage="delivery")
    if unread:
        add("Read new or edited sources and account for missing ones", "reviewer", unread, "delivery")
    if requested:
        add("Draft the outstanding answers" if p["state"] == "open" else "Triage after closure",
            "coordinator", requested, "delivery")
    if drafts:
        if p["state"] == "open":
            for key in drafts:
                add("Check draft destination, current text and posting authority",
                    p["drafts"][key].get("by", "writer"), [key], "delivery")
        else:
            add("Retire pending drafts after closure", "coordinator", drafts, "delivery")
    if intent == "reply":
        if not todos:
            add("Check the latest discussion and answer only outstanding requests", "writer", stage="delivery")
        return dict(result, next=todos, drafts=p["drafts"], sources=p["sources"], readback=p.get("readback"),
                    changes=p["changes"], feedback_current=p["feedback_current"], threads=p["threads"])
    if p["state"] != "open":
        for key in ["goal", *p["findings"]]:
            check = p["checks"].get(key)
            if not current(p, check) or check["status"] == "unknown":
                add("Verify on the current target", (check or {}).get("owner", "maintainer"), [key], "target")
            elif check["status"] == "fail":
                add("Track target failure independently", check["owner"], [key], "target")
        if not todos:
            add("Target verified. Retain evidence and extract reusable lessons", "maintainer", stage="done")
    else:
        author_pending = False
        if intent == "author" and not p["plan"]:
            add("Research existing paths and agree acceptance", "author", stage="author")
            author_pending = True
        elif (intent == "author" or p["plan"]) and (
                not p["implementation"] or p["implementation"]["head"] != p["head"]):
            add("Implement against the current plan and record checks", "author", stage="author")
            author_pending = True
        if active:
            add("Reconcile outstanding review attempts", "coordinator", active)
        for key in waiting:
            f = p["findings"][key]
            if not current(p, f) or f["status"] == "unknown":
                add("Replay the original acceptance check", "reviewer", [key])
            else:
                add("Address blocking finding" if f["blocking"] else "Follow up separately",
                    f["owner"], [key], "author" if f["blocking"] else "followup")
        approved = (current(p, last) and not p.get("full_required")
                    and last["independent"] and last["verdict"] == "approve")
        if not approved:
            add("Obtain a full independent review at this head and target", "reviewer")
        gates = p["gates"] or {}
        missing = [k for k in ("checks", "approvals", "mergeable", "discussions")
                   if not gates.get(k)]
        if p["observation"].get("draft") is not False:
            missing.append("non-draft")
        obs = p["observation"]
        if (obs.get("review", "").lower() in ("changes_requested", "changes requested")
                or obs.get("merge", "").lower() in ("conflicting", "blocked", "dirty")
                or obs.get("ci", "").lower() in ("failed", "failure", "pending", "running", "cancelled")):
            missing.append("reconcile queue status")
        if missing:
            add("Verify current integration and project gates", "maintainer", missing, "integration")
        if not (missing or blockers or active or open_questions or unresolved or drafts or recheck
                or unread or requested or p["node"] and not p["feedback_current"]
                or not approved or author_pending):
            add("Refresh the live PR before a human merge decision", "maintainer", stage="integration")
    plan = p["plan"] or {}
    related = recall(state, [plan.get("goal", ""), *plan.get("paths", []),
                             *(f["problem"] for f in p["findings"].values())], automatic=True)
    result.update(next=todos, last_full=last,
                  last_full_current=current(p, last) and not p.get("full_required"),
                  last_review=p["rounds"][-1] if p["rounds"] else None,
                  decisions=p["decisions"], changes=p["changes"], drafts=p["drafts"], readback=p.get("readback"),
                  feedback_current=p["feedback_current"], sources=p["sources"], threads=p["threads"])
    result.update(plan=p["plan"], implementation=p["implementation"], findings=p["findings"],
                  pending=waiting if p["state"] == "open" else [],
                  target_checks=p["checks"], lessons=related[:5], gates=p["gates"], notes=p["notes"])
    return result


def render(p):
    obs = p["observation"]
    lines = [f"#{p['pr']} · {p['state']} · {p['base']}  {p['head'][:10]} → {p['tip'][:10]}",
             f"Observed {obs['at']} · CI {obs.get('ci', 'unknown')} "
             f"on {obs.get('ci_revision', 'unknown')[:10]} · list complete {obs.get('complete', 'unknown')}"]
    lines.append(f"Draft {obs.get('draft', 'unknown')} · Review {obs.get('review', 'unknown')} "
                 f"· Merge {obs.get('merge', 'unknown')}")
    for role in ("reviewers", "teams", "assignees"):
        if role in obs:
            lines.append(f"{role} · {', '.join(obs[role]) or 'none'}")
    if "next" not in p:
        return "\n".join(lines)
    full = p.get("last_full")
    if full:
        lines.append(f"Last full review {full['run']} · {full['verdict']} · {full['head'][:10]} / "
                     f"{full['tip'][:10]} · {'current' if p['last_full_current'] else 'historical'}")
    for task in p["next"]:
        lines.append(f"- {task['owner']} · {task['task']}  {' '.join(task['items'])}".rstrip())
    for key, d in p.get("decisions", {}).items():
        if "answer" not in d:
            lines.append(f"{key} · {d['question']}")
    for key in p.get("pending", []):
        lines.append(f"{key} · {p['findings'][key]['check']}")
    for lesson in p.get("lessons", []):
        lines.append(f"Related #{lesson['pr']} · {lesson['id']} · {lesson['rule']}")
    for note in p.get("notes", [])[-3:]:
        lines.append(f"Recorded context · {note}")
    return "\n".join(lines)


def board(rows, scope, *, html=False):
    if not html:
        return "\n\n".join(map(render, rows)) or "No tracked PRs"
    title = escape(scope["repository"])
    stages = dict(all="All", review="Review", author="Author", decision="Decision",
                  delivery="Replies", integration="Integration", target="Acceptance",
                  followup="Follow-up", done="Verified")
    filters, rules = [], []
    for key, label in stages.items():
        count = sum(key == "all" or any(t["stage"] == key for t in r["next"]) for r in rows)
        if key != "all":
            if not count:
                continue
            rules.append(f"#{key}:checked~section article:not([data-tasks~={key}]){{display:none}}")
        filters.append(f'<input id="{key}" type="radio" name="filter"'
                       + (" checked" if key == "all" else "")
                       + f'><label for="{key}">{label} · {count}</label>')
    cards = []
    for row in rows:
        plan = row.get("plan") or {}
        tasks = "".join(
            f"<li><b>{escape(t['owner'])}</b> {escape(t['task'])} "
            f"<code>{escape(' '.join(t['items']))}</code></li>" for t in row["next"]
        )
        details = "".join(
            f"<p><b>{escape(k)}</b> {escape(f['problem'])}<br>Check · {escape(f['check'])}</p>"
            for k, f in row.get("findings", {}).items()
        )
        details += "".join(
            f"<p><b>{escape(k)} · {c['status']}</b> @ {c['tip'][:10]}<br>{escape(c['evidence'])}</p>"
            for k, c in row["target_checks"].items())
        review = row["last_full"]
        caption = "No full review"
        if review:
            caption = ("Current" if row["last_full_current"] else "Historical") + " · " + review["verdict"]
        categories = " ".join(sorted({t["stage"] for t in row["next"]}))
        heading = plan.get("goal") or ("Review requested" if row["state"] == "open"
                                       else "Target acceptance")
        ci = row["observation"].get("ci", "unknown")
        if row["observation"].get("ci_revision"):
            ci += " on " + row["observation"]["ci_revision"][:10]
        cards.append(f"""<article data-tasks="{categories}">
<header><strong>#{row['pr']}</strong> <span>{row['state']}</span></header>
<h2>{escape(heading)}</h2>
<code>{row['head'][:10]} → {escape(row['base'])} @ {row['tip'][:10]}</code>
<p>{escape(caption)} · CI {escape(ci)}</p>
<ul>{tasks}</ul><details><summary>Evidence and checks</summary>
{details}<pre>{escape(render(row))}</pre></details></article>""")
    return """<!doctype html><html lang="en"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Private PR board</title>
<style>
body{margin:4vw auto;padding:0 5vw;max-width:1320px;background:#f3f5ef;color:#172e2b;font:16px/1.55 system-ui}
h1{font-size:clamp(24px,4vw,46px);margin:.2em 0} h2{font-size:20px;line-height:1.25}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,370px),1fr));gap:18px;margin-top:22px}
article{background:white;border:1px solid #cad5d1;padding:22px;border-radius:15px;min-width:0}
header{display:flex;justify-content:space-between;font-size:20px}span,label{border-radius:20px;padding:4px 12px;background:#e2ede6;font-size:14px}
code,b,summary{color:#126554}li{margin:.6em 0}ul{padding:0;list-style:none}pre{white-space:pre-wrap}*{overflow-wrap:anywhere}
summary,label{cursor:pointer}input{margin:8px}input:checked+label{background:#16594d;color:white}
label{display:inline-block;margin:3px 12px 3px 0}input{position:absolute;opacity:0}
input:focus-visible+label{outline:3px solid #2874bd}article[data-tasks~=decision]{border-top:4px solid #d2972e}
""" + "".join(rules) + """
</style><body><b>PRIVATE / LOCAL SNAPSHOT</b><h1>""" + title.replace("/", "/<wbr>") + """</h1>
<p>""" + escape(scope["user"]) + """ · Refresh evidence before acting. No live synchronization.</p>
""" + "".join(filters) + """
<section>""" + ("".join(cards) or "<p>No tracked PRs</p>") + "</section></body></html>"
