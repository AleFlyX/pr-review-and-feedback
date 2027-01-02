"""Run the installed workflow in separate processes, with disposable local repositories."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

if __package__:
    from .fixture_git import fixture_env, fixture_git
else:
    from fixture_git import fixture_env, fixture_git


PACKAGE = Path(__file__).resolve().parents[1] / "skills/pr-review-and-feedback"
REPO = "forge.example/team/project"
HEAD, TIP, NEXT = ("a" * 40, "b" * 40, "c" * 40)
DAY = "2026-06-01T08:00:00Z"
LATER = "2026-06-02T08:00:00Z"
PLAN = dict(op="plan", goal="Preserve zero <script>alert(1)</script>", research="Check fallback",
            acceptance="Only missing means default", paths=["app/worker.py"])
FIX = dict(op="implement", author="sam", change="Handle zero", evidence="Local zero test")
FINDING = dict(op="finding", id="F1", owner="sam", problem="Saved zero lost", blocking=True,
               check="No override and saved zero must pause")
LESSON = dict(op="learn", id="L1", item="F1", rule="Test a saved zero", tags=["worker.py", "config"])
OBSERVE = dict(op="observe", state="open", at=DAY, draft=False)
DRAFT = dict(op="draft", id="D1", source="C1", summary="Answer the saved-zero question")
ATTEMPT = dict(op="attempt", id="D1", by="sam",
               body_digest=hashlib.sha256(b'"PRIVATE-C2"').hexdigest())
RECEIPT = dict(op="receipt", id="D1", remote="C2", by="sam", evidence="Read back matching answer")


def task(run, scope=None, reviewer="lee"):
    return dict(op="dispatch", run=run, reviewer=reviewer, scope=scope or ["*"])


def review(run, status="fixed", scope=None, verdict="approve", reviewer="lee"):
    return dict(task(run, scope, reviewer), op="review", independent=True, evidence="Checked diff",
                verdict=verdict, results=[dict(id="F1", status=status, evidence="Replayed zero")])


def gates(head=HEAD, tip=TIP):
    return dict(op="gates", tested_head=head, tested_tip=tip, checks=True,
                approvals=True, mergeable=True, discussions=True, evidence="Build 5, team review")


def frame(*events, pr=12, head=HEAD, tip=TIP, base="main"):
    return dict(pr=pr, head=head, base=base, tip=tip, events=list(events))


def queue():
    row = dict(kind="pr", number=12, state="open", head=HEAD, base="main", base_tip=TIP,
               reviewers=["lee"], ci_revision=NEXT, ci="passed", draft=False)
    return dict(repository=REPO, maintainer="lee", viewer="reader", target="main",
                scope="requested reviews", captured_at=DAY, complete=False, items=[row])


def comment(key, author, parent=None):
    stamp = datetime.now(timezone.utc).isoformat() if parent else DAY
    return dict(id=key, body="PRIVATE-" + key, createdAt=stamp, updatedAt=stamp, author={"login": author},
                replyTo={"id": parent} if parent else None)


def feedback():
    pr = dict(id="P12", number=12, state="OPEN", baseRepository=dict(nameWithOwner="team/project"),
              author={"login": "sam"}, url=f"https://{REPO}/pull/12", headRefOid=HEAD,
              updatedAt=DAY, baseRefName="main", baseRefOid=TIP)
    thread = dict(id="T1", isResolved=False, isOutdated=False, comments=[comment("C1", "lee")])
    return dict(pullRequest=pr, comments=[], reviews=[], reviewThreads=[thread])


def readback(data, viewer="sam", start=None):
    return dict(readback=dict(viewer=viewer, started_at=start or datetime.now(timezone.utc).isoformat()),
                feedback=data)


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name).resolve()
        self.repo = self.clone("private clone")
        self.store = self.repo / ".git/review-flow"
        self.path = self.store / "journal.json"
        self.script = shutil.copytree(PACKAGE, self.root / "installed") / "scripts/workflow.py"
        self.version = self.json("init")["version"]

    def clone(self, name):
        dest = self.root / name
        subprocess.run(["git", "init", "-q", str(dest)], check=True, env=fixture_env())
        return dest

    def cli(self, *args, data=None, cwd=None, fail=False, user="lee"):
        if isinstance(data, dict):
            data = json.dumps(data).encode()
        result = subprocess.run(
            [sys.executable, "-E", "-S", "-B", self.script, "--repo", REPO, "--user", user, *args],
            input=data, cwd=cwd or self.repo, capture_output=True, timeout=30,
            env=fixture_env(GIT_DIR=str(self.root / "wrong")),
        )
        error = result.stderr.decode("utf-8")
        self.assertNotIn("Traceback", error)
        self.assertNotIn("PRIVATE", error)
        if fail:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertFalse(result.stdout)
            return error
        self.assertEqual(result.returncode, 0, error)
        return result.stdout.decode("utf-8")

    def json(self, *args, **kwargs):
        return json.loads(self.cli(*args, **kwargs))

    def save(self, *events, fail=False, **kwargs):
        before = self.path.read_bytes()
        result = self.cli("apply", "-", "--expect", self.version, data=frame(*events, **kwargs),
                          fail=fail)
        if fail:
            self.assertEqual(before, self.path.read_bytes())
        else:
            self.version = json.loads(result)["version"]

    def sync(self, q, f=None, fail=False):
        (self.root / "queue").write_text(json.dumps(q), encoding="utf-8")
        args = ["sync", "--pr", "12", "--queue", str(self.root / "queue"), "--expect", self.version]
        if f is not None:
            args.extend(["--feedback", "-"])
        result = self.cli(*args, data=f, fail=fail)
        if not fail:
            self.version = json.loads(result)["version"]

    def step(self, intent="continue", pr="12"):
        return self.json("next", pr, "--intent", intent, "--json")["handoff"]

    def test_installed_guide_examples(self):
        guide = (self.script.parents[1] / "references/workflow.md").read_text(encoding="utf-8")
        batch, export, work, reply = [
            json.loads(text) for text in re.findall(r"```json\n(.*?)\n```", guide, re.DOTALL)]
        self.save(*batch["events"])
        self.sync(export)
        self.save(*work)
        self.assertEqual(self.json("brief", "12", "r1")["goal"], batch["events"][1]["goal"])
        self.save(*reply)
        self.assertEqual(self.step()["pending"], ["F1"])

    def test_round_trip_through_author_review_target_and_lessons(self):
        self.save(OBSERVE)
        self.assertIn("Research", self.step("author")["next"][0]["task"])
        self.save(PLAN, FIX, FINDING, task("one"))
        brief = self.json("brief", "12", "one")
        self.assertEqual(brief["checks"]["F1"], FINDING["check"])
        self.assertNotIn("evidence", brief)
        self.save(review("one", "open", verdict="changes"))
        self.save(LESSON, fail=True)
        self.save(dict(op="question", id="Q1", question="Default?", owner="pat"))
        self.assertEqual(self.step()["next"][0]["owner"], "pat")
        self.save(dict(op="decide", id="Q1", by="pat", answer="Only missing", evidence="Spec 2"))
        self.save(dict(OBSERVE, at=LATER), dict(FIX, fixes=["F1"]), head=NEXT)
        self.assertEqual(self.step()["pending"], ["F1"])
        self.save(task("two", ["F1"]), review("two", scope=["F1"]), LESSON, gates(NEXT), head=NEXT)
        self.assertFalse(self.step()["last_full_current"])
        self.assertIn("full independent", self.cli("next", "12"))
        self.save(task("three"), review("three"), gates(NEXT), head=NEXT)
        self.assertIn("human merge decision", self.cli("next", "12"))
        self.save(dict(OBSERVE, at="2026-06-03T00:00:00Z", state="merged"), head=NEXT, tip=NEXT)
        self.save(task("late"), head=NEXT, tip=NEXT, fail=True)
        self.assertNotIn("Address blocking", self.cli("next", "12"))
        check = dict(op="verify", item="goal", owner="pat", evidence="Target test", status="pass")
        self.save(check, dict(check, item="F1", status="fail", issue="OPS-1"), head=NEXT, tip=NEXT)
        self.assertIn("independently", self.cli("next", "12"))
        self.assertFalse(self.json("recall", "worker.py"))
        self.save(dict(check, item="F1"), dict(LESSON, id="L2"), head=NEXT, tip=NEXT)
        self.assertIn("Target verified", self.cli("next", "12"))
        self.save(OBSERVE, dict(PLAN, goal="Update parser"), pr=19)
        self.assertEqual(self.step(pr="19")["lessons"][0]["id"], "L2")
        self.save(dict(op="retire", id="L2", reason="Policy changed"), head=NEXT, tip=NEXT)
        self.assertFalse(self.step(pr="19")["lessons"])
        self.save(dict(OBSERVE, at="2026-06-04T00:00:00Z", state="merged"), head=NEXT)
        self.assertIn("Verify on the current target", self.cli("next", "12"))

    def test_dispatch_contract_retries_and_previous_generation(self):
        self.save(OBSERVE, PLAN, FIX, FINDING)
        for run in ("x", "y", "z"):
            self.save(task(run), dict(op="cancel", run=run, reason="No response"))
        self.save(task("again"), fail=True)
        self.save(dict(task("again"), retry_reason="New reviewer environment"))
        self.save(task("overlap", ["F1"]), fail=True)
        self.save(review("again", scope=["F1"]), fail=True)
        self.save(dict(review("again"), results=[]), fail=True)
        self.save(review("again", status="partial"), fail=True)
        self.save(dict(OBSERVE, at=LATER), tip=NEXT)
        self.save(review("again"), tip=NEXT, fail=True)
        self.save(gates(), tip=NEXT, fail=True)
        self.save(task("self", reviewer="Sam"), review("self", reviewer="Sam"), tip=NEXT, fail=True)
        self.save(dict(OBSERVE, at=LATER), fail=True)
        self.save(OBSERVE, fail=True)
        self.save(dict(op="note", text="stale frame"), fail=True)
        self.save(task("new"), review("new"), gates(tip=NEXT), tip=NEXT)
        self.assertIn("human merge", self.cli("next", "12"))
        self.assertNotIn("Implement against", self.cli("next", "12"))

    def test_scope_limited_status_board_and_markup(self):
        self.save(OBSERVE, PLAN, FIX, FINDING)
        self.assertNotIn("findings", self.step("status"))
        self.assertNotIn("next", self.step("status"))
        self.assertNotIn("implementation", self.step("reply"))
        self.assertNotIn("full independent", self.cli("next", "12", "--intent", "reply"))
        html = self.cli("board", "--format", "html")
        self.assertIn("default-src 'none'", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)
        self.assertIn("F1", html)
        self.assertIn("#12", self.cli("board"))
        self.assertEqual(self.json("board", "--format", "json")["items"], [self.step()])
        self.assertEqual(self.json("check")["position"], 1)

    def test_readback_is_separate_from_resolution_and_edited_sources(self):
        f, q = feedback(), queue()
        self.sync(q, f)
        self.assertEqual(self.cli("fingerprint", "-", data=b"PRIVATE-C2\r\n").strip(),
                         ATTEMPT["body_digest"])
        self.assertFalse(self.step("status")["observation"]["complete"])
        self.save(DRAFT, ATTEMPT)
        self.save(ATTEMPT, fail=True)
        self.save(RECEIPT, fail=True)
        self.save(dict(op="unsent", id="D1", evidence="Timed out"), fail=True)
        self.save(dict(DRAFT, id="D2"), fail=True)
        self.assertIn("uncertain", self.cli("next", "12"))
        thread = f["reviewThreads"][0]
        thread["comments"].append(comment("C2", "sam", "C1"))
        self.sync(q, f)
        self.save(dict(RECEIPT, by="pat"), fail=True)
        self.save(dict(op="unsent", id="D1", evidence="Missing"), fail=True)
        self.save(RECEIPT)
        resolve = dict(op="resolve", id="D1", evidence="T1 resolved")
        self.save(resolve, fail=True)
        thread["isResolved"] = True
        self.sync(q, f)
        self.save(resolve)
        self.save(dict(DRAFT, id="D2"), fail=True)
        thread["comments"][0].update(body="PRIVATE new request", updatedAt=LATER)
        self.sync(q, f)
        result = self.step("reply")
        self.assertEqual(result["changes"]["edited"], ["C1"])
        self.assertEqual(result["sources"]["C1"]["disposition"], "unread")
        self.assertEqual(result["drafts"]["D1"]["status"], "sent")
        self.assertNotIn(b"PRIVATE", self.path.read_bytes())
        self.save(dict(DRAFT, id="D2"))
        thread["comments"].pop()
        self.sync(q, f)
        self.assertIn("C2", self.step()["changes"]["missing"])
        self.assertIn("without resending", self.cli("next", "12"))
        self.save(dict(ATTEMPT, id="D2"), fail=True)
        self.save(dict(op="discard", id="D2", evidence="Refresh first"))
        self.save(dict(op="assess", sources=["C2"], action="missing", reason="Visibility lost"))

    def test_reopen_edited_delivery_and_closed_followup(self):
        f, q = feedback(), queue()
        thread = f["reviewThreads"][0]
        self.sync(q, f)
        self.save(DRAFT, ATTEMPT)
        thread["comments"].extend([comment("other", "lee", "C1"), comment("wrong", "sam", "C1")])
        thread["comments"][1]["body"] = "PRIVATE-C2"
        thread["comments"][2]["body"] = "Unrelated"
        self.sync(q, f)
        self.save(dict(RECEIPT, by="lee", remote="other"), fail=True)
        self.save(dict(RECEIPT, remote="wrong"), fail=True)
        thread["comments"].append(comment("C2", "saM", "C1"))
        thread["isResolved"] = True
        self.sync(q, f)
        resolve = dict(op="resolve", id="D1", evidence="Re-read T1")
        self.save(RECEIPT, resolve)
        thread["isResolved"] = False
        self.sync(q, f)
        self.assertNotIn("resolution", self.step()["drafts"]["D1"])
        self.assertEqual(self.step()["sources"]["C1"]["disposition"], "unread")
        thread["comments"][3]["body"] = "Revised explanation"
        self.sync(q, f)
        self.save(dict(op="assess", sources=["C1", "C2", "other", "wrong"], action="noted", reason="Read"))
        self.assertIn("without resending", self.cli("next", "12"))
        self.save(dict(op="reconcile", id="D1", outcome="confirmed", evidence="Same answer"))
        self.assertNotIn("without resending", self.cli("next", "12"))
        self.save(dict(DRAFT, source="other", id="D2"))
        q["items"][0]["state"] = "closed"
        q["captured_at"] = LATER
        f["pullRequest"]["state"] = "CLOSED"
        thread["comments"][0]["body"] = "Follow-up"
        self.sync(q, f)
        self.save(dict(op="verify", item="goal", status="pass", owner="pat", evidence="Live"))
        self.assertIn("Retire pending", self.cli("next", "12", "--intent", "reply"))
        self.assertNotIn("Target verified", self.cli("next", "12"))
        thread["isResolved"] = True
        self.sync(q, f)
        self.assertNotIn("Verify on the current target", self.cli("next", "12"))

    def test_timeout_replay_changed_revision_and_lost_receipt(self):
        f, q = feedback(), queue()
        thread = f["reviewThreads"][0]
        self.sync(q, f)
        self.save(dict(DRAFT, by="sam"))
        self.assertNotIn("Read new", self.cli("next", "12"))
        self.save(dict(ATTEMPT, by="lee"), fail=True)
        self.save(ATTEMPT)
        self.sync(q, f)
        unsent = dict(op="unsent", id="D1", evidence="No reply")
        self.save(unsent, fail=True)
        thread["comments"].append(comment("C2", "SAM", "C1"))
        q["captured_at"] = datetime.now(timezone.utc).isoformat()
        self.sync(q, f)
        self.save(unsent, fail=True)
        thread["comments"].pop()
        self.sync(q, f)
        self.save(unsent, fail=True)
        lost = dict(op="reconcile", id="D1", remote="C2", evidence="Confirmed deletion", outcome="lost")
        self.save(lost, fail=True)
        self.sync(q, readback(f, viewer="reader"))
        self.save(lost, fail=True)
        self.sync(q, readback(f))
        self.save(lost)
        self.assertEqual(self.step()["drafts"]["D1"]["status"], "lost")
        self.save(dict(DRAFT, id="D2"), dict(ATTEMPT, id="D2"))
        q["captured_at"] = datetime.now(timezone.utc).isoformat()
        self.sync(q, readback(f))
        self.save(dict(unsent, id="D2"))
        self.save(dict(DRAFT, id="D3"), dict(ATTEMPT, id="D3"))
        thread["comments"].append(dict(comment("C3", "sam", "C1"), body="PRIVATE-C2"))
        self.sync(q, f)
        self.save(dict(RECEIPT, id="D3", remote="C3"))
        thread["comments"].pop()
        q["captured_at"] = datetime.now(timezone.utc).isoformat()
        q["items"][0]["head"] = f["pullRequest"]["headRefOid"] = NEXT
        self.sync(q, f)
        self.save(dict(DRAFT, id="D4"), head=NEXT, fail=True)

    def test_new_queue_cannot_make_old_or_partial_feedback_prove_non_delivery(self):
        f, q = feedback(), queue()
        self.sync(q, f)
        old = readback(f)
        self.save(DRAFT, ATTEMPT)
        unsent = dict(op="unsent", id="D1", evidence="Verified non-delivery")
        q["captured_at"] = datetime.now(timezone.utc).isoformat()
        for data in (f, old, readback(f, viewer="limited"), readback(dict(f, reviewThreads=[]))):
            self.sync(q, data)
            self.save(unsent, fail=True)
            self.assertEqual(self.step("reply")["drafts"]["D1"]["status"], "uncertain")
        self.sync(q, readback(f, start="9999-01-01T00:00:00Z"), fail=True)
        self.sync(q, old, fail=True)
        self.sync(q, readback(f))
        self.sync(q, f)
        self.save(unsent, fail=True)
        self.sync(q, readback(f, viewer="SAM"))
        self.assertEqual(self.step("reply")["readback"]["viewer"], "SAM")
        self.assertNotIn("readback", self.step("status"))
        self.save(unsent)
        self.assertEqual(self.step("reply")["drafts"]["D1"]["status"], "discarded")
        self.assertNotIn(b"PRIVATE", self.path.read_bytes())

    def test_missing_thread_root_cannot_turn_a_reply_into_a_new_destination(self):
        q, f = queue(), feedback()
        rows = f["reviewThreads"][0]["comments"]
        rows.append(comment("C4", "lee", "C1"))
        self.sync(q, f)
        self.save(dict(DRAFT, source="C4"), ATTEMPT)
        q["captured_at"] = datetime.now(timezone.utc).isoformat()
        rows.pop(0)
        rows[0]["replyTo"] = None
        rows.append(dict(comment("C2", "sam", "C1"), replyTo=None))
        self.sync(q, readback(f))
        self.save(dict(op="unsent", id="D1", evidence="No reply under C4"), fail=True)
        self.assertEqual(self.step("reply")["drafts"]["D1"]["status"], "uncertain")

    def test_loss_cannot_override_another_matching_reply_or_a_newer_confirmation(self):
        q, f = queue(), feedback()
        self.sync(q, f)
        self.save(DRAFT, ATTEMPT)
        rows = f["reviewThreads"][0]["comments"]
        rows.extend([comment("C2", "sam", "C1"), dict(comment("C3", "sam", "C1"), body="PRIVATE-C2")])
        self.sync(q, f)
        rows.pop(1)
        self.sync(q, readback(f))
        lost = dict(op="reconcile", id="D1", outcome="lost", evidence="Missing reply")
        self.save(dict(lost, remote="C2"), fail=True)
        self.save(dict(RECEIPT, remote="C3"))
        stale = readback(feedback())
        rows[1]["body"] = "Edited answer"
        self.sync(q, f)
        self.save(dict(op="reconcile", id="D1", outcome="confirmed", evidence="Edited answer valid"))
        self.sync(q, stale)
        self.save(lost, fail=True)
        self.sync(q, readback(feedback()))
        self.save(lost)
        rows[1]["body"] = "PRIVATE-C2"
        self.sync(q, readback(f))
        self.save(dict(DRAFT, id="D2"), fail=True)

    def test_readback_upgrade_preview_restore_and_rollback(self):
        q, f = queue(), feedback()
        self.sync(q, f)
        first = self.cli("backup").encode()
        wrapped = readback(f)
        preview = self.json("sync", "--pr", "12", "--queue", str(self.root / "queue"),
                            "--feedback", "-", data=wrapped)
        self.assertEqual((preview["schema"], preview["proposed_schema"]), (1, 2))
        self.assertEqual(self.cli("backup").encode(), first)
        self.sync(q, wrapped)
        self.save(DRAFT)
        self.json("rollback", "2", "--expect", self.version)
        self.assertEqual(self.json("check")["schema"], 2)
        self.assertFalse(self.step()["drafts"])
        archive = self.cli("backup").encode()
        other = self.clone("recover readback")
        token = self.json("init", cwd=other)["version"]
        old = self.json("restore", "-", "--expect", token, data=first, cwd=other)
        self.assertEqual(old["schema"], 1)
        recovered = self.json("restore", "-", "--expect", old["version"], data=archive, cwd=other)
        self.assertEqual(recovered["schema"], 2)
        self.assertEqual(self.json("show", "12", cwd=other), self.json("show", "12"))
        self.cli("restore", "-", "--expect", recovered["version"], data=first, cwd=other, fail=True)

    def test_identity_and_decisions_in_independent_review(self):
        q = queue()
        self.sync(q)
        self.save(task("x"), dict(review("x"), results=[]), fail=True)
        q["items"][0]["author"] = "sam"
        q["captured_at"] = LATER
        self.sync(q)
        f = feedback()
        f["pullRequest"]["author"]["login"] = "dan"
        self.sync(q, f, fail=True)
        self.save(task("self", reviewer="sam"), dict(review("self", reviewer="sam"), results=[]),
                  fail=True)
        self.save(FINDING, dict(op="question", id="Q", question="Which default?", owner="pat"))
        answer = dict(op="decide", id="Q", by="pat", answer="25", evidence="Policy")
        self.save(dict(answer, by="sam"), fail=True)
        self.save(answer, task("one"))
        self.assertEqual(self.json("brief", "12", "one")["decisions"]["Q"]["answer"], "25")
        self.save(dict(review("one"), independent=False))
        self.save(LESSON, fail=True)
        self.save(PLAN, dict(FIX, author="pat"), PLAN, FIX)
        self.save(task("two", reviewer="@Pat"), review("two", reviewer="@Pat"), fail=True)

    def test_reject_ambiguous_or_misaligned_inputs(self):
        q, f = queue(), feedback()
        for change in [dict(items=[]), dict(items=q["items"] * 2), dict(target="release"),
                       dict(repository="mirror.example/team/project"), dict(maintainer="pat"),
                       dict(captured_at="2026-06-01T12:00:00")]:
            self.sync(dict(q, **change), f, fail=True)
        for change in [dict(url="https://mirror.example/team/project/pull/12"), dict(baseRefOid=NEXT),
                       dict(number=13), dict(headRefOid=NEXT), dict(state="CLOSED")]:
            self.sync(q, dict(f, pullRequest=dict(f["pullRequest"], **change)), fail=True)
        self.sync(q, dict(f, comments=[comment("C1", "lee")]), fail=True)
        self.save(OBSERVE, dict(op="feedback"), fail=True)
        self.assertEqual(self.json("check")["position"], 0)
        self.sync(q, f)
        self.save(task("self", reviewer="sam"), dict(review("self", reviewer="sam"), results=[]),
                  fail=True)
        self.sync(dict(q, captured_at=LATER))
        self.save(DRAFT, fail=True)
        self.sync(q, f, fail=True)
        self.sync(dict(q, captured_at=LATER), dict(f, pullRequest=dict(f["pullRequest"], id="P2")),
                  fail=True)

    def test_preview_compare_and_swap_history_and_undo(self):
        data = frame(OBSERVE)
        preview = self.json("apply", "-", data=data)
        self.assertEqual(preview["version"], self.version)
        self.assertEqual(self.json("check")["position"], 0)
        args = ["apply", "-", "--expect", self.version, "--id", "one"]
        self.version = self.json(*args, data=data)["version"]
        self.assertEqual(self.json(*args, data=data)["result"], "already recorded")
        self.cli(*args, data=frame(PLAN), fail=True)
        self.cli(*args[:-2], data=frame(PLAN), fail=True)
        self.save(PLAN)
        self.assertIsNone(self.json("show", "12", "--at", "1")["plan"])
        self.assertEqual(self.json("rollback", "1")["result"], "preview")
        self.version = self.json("rollback", "1", "--expect", self.version)["version"]
        self.assertIsNone(self.json("show", "12")["plan"])
        self.assertEqual(len(self.json("history", "--pr", "12")), 3)
        self.cli("rollback", "0", "--expect", self.version, fail=True)
        self.save(PLAN, FIX)
        self.cli("rollback", "3", "--expect", self.version, fail=True)

    def test_linked_checkout_concurrent_writers(self):
        fixture_git(self.repo, "-c", "user.name=Example", "-c", "user.email=test@example.invalid",
                    "commit", "-q", "--allow-empty", "-m", "initial")
        linked = self.root / "linked"
        fixture_git(self.repo, "worktree", "add", "--detach", str(linked))
        self.assertEqual(self.json("check", cwd=linked)["version"], self.version)
        self.save(OBSERVE)

        def write(n):
            return subprocess.run(
                [sys.executable, "-E", "-S", "-B", self.script, "--repo", REPO, "--user", "lee",
                 "apply", "-", "--expect", self.version],
                cwd=linked if n % 2 else self.repo, capture_output=True, timeout=30, env=fixture_env(),
                input=json.dumps(frame(dict(op="note", text=str(n)))).encode())

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(write, range(6)))
        self.assertEqual(sum(r.returncode == 0 for r in results), 1)
        self.assertTrue(all(b"Traceback" not in r.stderr for r in results))
        self.assertEqual(len(self.json("show", "12")["notes"]), 1)
        self.assertEqual(fixture_git(self.repo, "status", "--porcelain"), b"")

    def test_restore_preserves_instance_and_refuses_forks_and_corruption(self):
        self.save(OBSERVE)
        first = self.cli("backup").encode()
        self.save(PLAN)
        archive = self.cli("backup").encode()
        self.cli("restore", "-", "--expect", self.version, data=first, fail=True)
        self.cli("init", fail=True)
        self.cli("check", user="pat", fail=True)
        other = self.clone("recovered")
        token = self.json("init", cwd=other)["version"]
        self.assertEqual(self.json("restore", "-", data=archive, cwd=other)["proposed_position"], 2)
        saved = self.json("restore", "-", "--expect", token, data=archive, cwd=other)
        self.assertNotEqual(saved["version"], self.version)
        self.assertEqual(self.json("history", cwd=other), self.json("history"))
        self.save(FIX)
        self.json("apply", "-", "--expect", saved["version"], data=frame(FINDING), cwd=other)
        self.cli("restore", "-", data=self.path.read_bytes(), cwd=other, fail=True)
        doc = json.loads(first)["document"]
        doc["version"] = 99
        checksum = hashlib.sha256(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        self.cli("restore", "-", data=dict(document=doc, checksum=checksum), fail=True)
        self.path.write_bytes(archive.replace(b"fallback", b"PRIVATE"))
        self.assertIn("checksum", self.cli("check", fail=True))
        self.cli("init", fail=True)
        self.cli("restore", "-", data=archive, fail=True)

    def test_unsafe_paths_and_bad_input(self):
        for data in [b'{"PRIVATE":1,"PRIVATE":2}', b'{"PRIVATE":1.5}', b"\xffPRIVATE", b"null"]:
            self.cli("apply", "-", data=data, fail=True)
        self.save(OBSERVE, dict(op="note", text="PRIVATE\x1b[31m"), fail=True)
        self.assertEqual(self.json("check")["position"], 0)
        extra = self.store / ".pending-example"
        extra.write_bytes(b"PRIVATE")
        self.assertEqual(self.json("check")["pending_files"], 1)
        os.link(self.path, self.root / "hardlink")
        self.cli("check", fail=True)
        if os.name == "posix":
            (self.root / "hardlink").unlink()
            self.path.chmod(0o644)
            self.cli("check", fail=True)
            self.path.chmod(0o600)
            self.store.rename(self.root / "elsewhere")
            self.store.symlink_to(self.root / "elsewhere", target_is_directory=True)
            self.cli("check", fail=True)
            self.cli("init", fail=True)
