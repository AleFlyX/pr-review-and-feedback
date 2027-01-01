"""Process experiments on a disposable light workspace. No installed writer or network."""

import errno
import multiprocessing
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest
from dataclasses import dataclass, replace

if __package__:
    from .fixture_git import fixture_env, fixture_git
else:
    from fixture_git import fixture_env, fixture_git


# Exercise either package layout without importing the workspace CLI in the test runner.
SCRIPTS, = (p.parent for p in (Path(__file__).resolve().parents[1] / "skills")
            .glob("*/scripts/workspace.py"))
TARGET = "github.com/example/club"
OWNER = "alex"
HUMAN = b"- [ ] Issue 31: Mina decides.\r\n"


@dataclass(frozen=True)
class Receipt:
    """Synthetic GitHub comment. No platform ID means delivery is unknown."""
    pr: int
    comment: int | None
    head: str = "H1"
    findings: tuple = ("R1",)
    note: str = "Sent to Lee"

    @property
    def key(self):
        return f"prs/{self.pr}/published/C{self.comment}.md"

    @property
    def facts(self):
        items = ",".join(sorted(self.findings))
        return f"# {TARGET} PR {self.pr} C{self.comment} {self.head} {items}\n".encode()

    def draft(self, finding):
        return f"- [ ] PR {self.pr} {finding} {self.head} draft\n".encode()

    def delivered(self, finding):
        return (f"- [ ] PR {self.pr} {finding} {self.head} waiting for Lee "
                f"[C{self.comment}]({self.key})\n").encode()


FIRST = Receipt(17, 81)
OTHER = Receipt(73, 92)


def action_state(rows, event):
    """Recognize only the fixture's action rows. Prose may also link to a receipt."""
    # Check the reverse relation too. A receipt for R1 cannot confirm a link on R2.
    actions = (b"- [ ] PR ", b"- [x] PR ", b"- [X] PR ")
    link = f"]({event.key})".encode()
    bound = [row for row in rows if row.startswith(actions) and link in row]
    if bound and sorted(bound) != sorted(event.delivered(f) for f in event.findings):
        return "conflict"
    states = set()
    for finding in event.findings:
        prefixes = tuple(f"- [{box}] PR {event.pr} {finding} ".encode() for box in " xX")
        matches = [row for row in rows if row.startswith(prefixes)]
        if matches == [event.draft(finding)]:
            states.add("draft")
        elif matches == [event.delivered(finding)]:
            states.add("sent")
        else:
            return "conflict"
    return states.pop() if len(states) == 1 else "conflict"


def reconcile(files, notes, event, before, checkpoint):
    """Fixture protocol. Accept only the exact synthetic draft rows or their links."""
    if event.comment is None:
        return "unconfirmed"
    if not event.findings or len(set(event.findings)) != len(event.findings):
        return "conflict"
    detail = notes / event.key
    rows = before.splitlines(keepends=True)
    saved = files._read(detail)
    if saved is not None and (
        not saved.startswith(event.facts) or not saved[len(event.facts):].endswith(b"\n")
    ):
        return "conflict"
    state = action_state(rows, event)
    if state == "sent" and saved is not None:
        return "unchanged"
    if state != "draft":
        return "conflict"

    # Check prior links in both directions before claiming another draft on this PR.
    existing = list(detail.parent.glob("C*.md"))
    paths = {path.relative_to(notes).as_posix().encode() for path in existing}
    prefixes = tuple(f"- [{box}] PR {event.pr} ".encode() for box in " xX")
    for row in rows:
        if row.startswith(prefixes) and b" waiting for Lee [C" in row:
            target = row.rstrip().rpartition(b"](")[2].removesuffix(b")")
            if target not in paths:
                return "conflict"
    for other in existing:
        if other == detail:
            continue
        header, _, body = (files._read(other) or b"").partition(b"\n")
        if not body.endswith(b"\n"):
            return "conflict"
        try:
            _, head, findings = header.decode().rsplit(" ", 2)
            prior = Receipt(event.pr, int(other.stem[1:]), head, tuple(findings.split(",")))
        except ValueError:
            return "conflict"
        if header + b"\n" != prior.facts or action_state(rows, prior) != "sent":
            return "conflict"

    for finding in event.findings:
        rows[rows.index(event.draft(finding))] = event.delivered(finding)
    original = saved or event.facts + event.note.encode() + b"\n"
    if saved is None:
        files._publish(detail, None, original)
    checkpoint("detail")
    if files._read(detail) != original:
        return "conflict"
    tracker = notes / "PR-FOLLOWUPS.md"
    after = b"".join(rows)
    try:
        files._publish(tracker, before, after)
    except ValueError as exc:
        if "Concurrent edit restored" not in str(exc):
            raise
        return "restored"
    checkpoint("tracker")
    if files._read(detail) != original or files._read(tracker) != after:
        return "conflict"
    return "recovered" if saved is not None else "recorded"


def writer(tree, expected, event, pause, pipe):
    """Run in a fresh interpreter. Stop only at explicit pipe handshakes."""
    os.chdir(tree)
    sys.path.insert(0, str(SCRIPTS))
    import workspace
    import workspace_templates as files

    def checkpoint(phase):
        if phase == pause:
            pipe.send(phase)
            pipe.recv()

    if pause in ("before exchange", "exchanged"):
        install = files._install

        def observe(staged, path, replacing):
            # Observe one real exchange. A subsequent rollback runs normally.
            if replacing:
                files._install = install
                checkpoint("before exchange")
            install(staged, path, replacing)
            if replacing:
                checkpoint("exchanged")

        files._install = observe

    def attempt():
        notes, _, legacy = workspace.locations()
        if notes != expected or any(workspace.present(p) for p in legacy):
            raise RuntimeError("Expected the disposable Git common directory")
        tracker = notes / workspace.TRACKER
        before = files._read(tracker)
        pipe.send(before)
        if pipe.recv() == "unprotected":
            # Negative control: two reviewers save entire snapshots with no guard.
            tracker.write_bytes(before.replace(event.draft("R1"), event.delivered("R1")))
            return "overwritten"

        locked = False
        try:
            with files._locked(notes):
                locked = True
                if files._read(tracker) != before:
                    return "stale"
                if workspace.read_identity(tracker) != (TARGET, OWNER):
                    return "wrong scope"
                if any(notes.rglob(".review-stage-*")):
                    return "inspect"
                checkpoint("locked")
                return reconcile(files, notes, event, before, checkpoint)
        except OSError as exc:
            if not locked and exc.errno in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                return "busy"
            raise

    pipe.send(attempt())


class ReceiptTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.repo = root / "main"
        self.linked = root / "其他 worktree"
        subprocess.run(["git", "init", "-q", self.repo], check=True, env=fixture_env())
        fixture_git(self.repo, "-c", "user.name=Test", "-c", "user.email=a@example.org",
                    "commit", "-qm", "start", "--allow-empty")
        fixture_git(self.repo, "worktree", "add", "-q", "--detach", str(self.linked))
        subprocess.run(
            [sys.executable, "-B", SCRIPTS / "workspace.py", "init",
             "--target", TARGET, "--user", OWNER],
            cwd=self.repo, check=True, env=fixture_env(), capture_output=True,
        )
        self.notes = self.repo / ".git/review-workspace"
        self.tracker = self.notes / "PR-FOLLOWUPS.md"
        for event in (FIRST, OTHER):
            (self.notes / event.key).parent.mkdir(parents=True)
        self.detail = self.notes / FIRST.key
        self.initial = (self.tracker.read_bytes() + HUMAN + FIRST.draft("R1")
                        + FIRST.draft("R2") + OTHER.draft("R1"))
        self.tracker.write_bytes(self.initial)

    def start(self, event=FIRST, *, tree=None, pause=None):
        ctx = multiprocessing.get_context("spawn")
        parent, child = ctx.Pipe()
        process = ctx.Process(target=writer, args=(
            tree or self.repo, self.notes, event, pause, child,
        ))
        process.start()
        child.close()

        def cleanup():
            if process.is_alive():
                process.kill()
            process.join(10)
            parent.close()
            process.close()

        self.addCleanup(cleanup)
        self.assertEqual(self.receive(parent), self.tracker.read_bytes())
        return process, parent

    def receive(self, pipe):
        self.assertTrue(pipe.poll(30), "writer did not reach checkpoint")
        return pipe.recv()

    def result(self, worker):
        process, pipe = worker
        result = self.receive(pipe)
        process.join(30)
        self.assertEqual(process.exitcode, 0)
        return result

    def finish(self, worker, expected, command="continue"):
        worker[1].send(command)
        self.assertEqual(self.result(worker), expected)

    def pause(self, worker, phase):
        process, pipe = worker
        pipe.send("continue")
        self.assertEqual(self.receive(pipe), phase)
        self.assertTrue(process.is_alive())

    def test_two_unprotected_writers_lose_the_first_update(self):
        first = self.start()
        second = self.start(OTHER, tree=self.linked)
        self.finish(first, "overwritten", "unprotected")
        self.assertIn(FIRST.delivered("R1"), self.tracker.read_bytes())
        self.finish(second, "overwritten", "unprotected")
        self.assertEqual(self.tracker.read_bytes(),
                         self.initial.replace(OTHER.draft("R1"), OTHER.delivered("R1")))

    def test_race_without_choosing_a_winner(self):
        events = (FIRST, OTHER)
        workers = (self.start(), self.start(OTHER, tree=self.linked))
        for _, pipe in workers:
            pipe.send("continue")
        outcomes = [self.result(worker) for worker in workers]
        self.assertEqual(outcomes.count("recorded"), 1, outcomes)
        expected = self.initial
        for event, outcome in zip(events, outcomes):
            if outcome != "recorded":
                self.assertIn(outcome, ("busy", "stale"))
                self.finish(self.start(event), "recorded")
            expected = expected.replace(event.draft("R1"), event.delivered("R1"))
            self.assertTrue((self.notes / event.key).is_file())
        self.assertEqual(self.tracker.read_bytes(), expected)

    def test_live_lock_stale_snapshot_and_fresh_retry(self):
        first = self.start(pause="detail")
        second = self.start(OTHER, tree=self.linked)
        self.pause(first, "detail")
        self.finish(self.start(OTHER, tree=self.linked), "busy")
        self.assertFalse((self.notes / OTHER.key).exists())
        self.finish(first, "recorded")
        self.finish(second, "stale")
        self.assertFalse((self.notes / OTHER.key).exists())
        self.finish(self.start(OTHER, tree=self.linked), "recorded")
        expected = self.initial.replace(FIRST.draft("R1"), FIRST.delivered("R1"))
        self.assertEqual(self.tracker.read_bytes(),
                         expected.replace(OTHER.draft("R1"), OTHER.delivered("R1")))

    def test_same_receipt_from_two_worktrees(self):
        replay = replace(FIRST, note="已发出")
        a = self.start(pause="detail")
        b = self.start(replay, tree=self.linked)
        self.pause(a, "detail")
        self.finish(b, "busy")
        self.finish(a, "recorded")
        before = self.snapshot()
        self.finish(self.start(replay, tree=self.linked), "unchanged")
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.tracker.read_bytes().count(FIRST.delivered("R1")), 1)
        self.assertIn(FIRST.draft("R2"), self.tracker.read_bytes())

    def test_unconfirmed_delivery_never_updates_either_file(self):
        before = self.snapshot()
        self.finish(self.start(replace(FIRST, comment=None)), "unconfirmed")
        self.assertEqual(self.snapshot(), before)

    def test_one_receipt_many_findings_and_reworded_replay(self):
        event = replace(FIRST, findings=("R1", "R2"))
        replay = replace(event, note="已发出", findings=("R2", "R1"))
        self.finish(self.start(event), "recorded")
        before = self.snapshot()
        self.finish(self.start(replay, tree=self.linked), "unchanged")
        for changed in (FIRST, replace(event, head="H2")):
            self.finish(self.start(changed), "conflict")
        self.assertEqual(self.snapshot(), before)
        for finding in event.findings:
            self.assertEqual(self.tracker.read_bytes().count(event.delivered(finding)), 1)
        self.assertEqual(self.detail.read_bytes(), event.facts + b"Sent to Lee\n")
        second = replace(OTHER, comment=81, note="")
        self.finish(self.start(second), "recorded")
        self.finish(self.start(second), "unchanged")
        self.assertEqual(len(list(self.notes.rglob("C81.md"))), 2)

    def snapshot(self):
        return {p: (p.read_bytes(), p.stat().st_mtime_ns)
                for p in self.notes.rglob("*.md")}

    def interrupt(self, phase):
        worker = self.start(pause=phase)
        self.pause(worker, phase)
        process, _ = worker
        process.kill()
        process.join(30)
        self.assertEqual(process.exitcode, -signal.SIGTERM if os.name == "nt" else -signal.SIGKILL)

    def test_kill_before_first_file(self):
        self.interrupt("locked")
        self.assertFalse(self.detail.exists())
        self.assertEqual(self.tracker.read_bytes(), self.initial)
        self.finish(self.start(tree=self.linked), "recorded")

    def test_kill_between_files_keeps_human_edit_and_original_receipt(self):
        self.interrupt("detail")
        self.assertEqual(self.tracker.read_bytes(), self.initial)
        first = self.detail.read_bytes()
        self.finish(self.start(OTHER, tree=self.linked), "recorded")
        updated = self.tracker.read_bytes() + b"Another human note\n"
        self.tracker.write_bytes(updated)
        event = replace(FIRST, note="Different wording on retry")
        self.finish(self.start(event, tree=self.linked), "recovered")
        self.assertEqual(self.detail.read_bytes(), first)
        self.assertEqual(self.tracker.read_bytes(),
                         updated.replace(FIRST.draft("R1"), FIRST.delivered("R1")))
        self.finish(self.start(event), "unchanged")

    def test_kill_after_both_files_before_acknowledgement(self):
        self.interrupt("tracker")
        before = self.snapshot()
        self.finish(self.start(replace(FIRST, note="Sent again?"), tree=self.linked),
                    "unchanged")
        self.assertEqual(self.snapshot(), before)
        self.detail.unlink()
        self.finish(self.start(), "conflict")
        another = replace(FIRST, comment=82, findings=("R2",))
        self.finish(self.start(another), "conflict")
        self.assertFalse(self.detail.exists())
        self.assertFalse((self.notes / another.key).exists())

    def test_kill_during_exchange_retains_displaced_file_for_inspection(self):
        self.interrupt("exchanged")
        staged, = self.notes.glob(".review-stage-*")
        self.assertEqual(staged.read_bytes(), self.initial)
        self.assertIn(FIRST.delivered("R1"), self.tracker.read_bytes())
        before = self.snapshot()
        self.finish(self.start(tree=self.linked), "inspect")
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(staged.read_bytes(), self.initial)

    def test_editor_save_after_final_read_survives_and_retry_keeps_it(self):
        worker = self.start(pause="before exchange")
        self.pause(worker, "before exchange")
        editor = self.notes / "editor.tmp"
        edited = self.initial + b"Late editor note\n"
        editor.write_bytes(edited)
        editor.replace(self.tracker)
        self.finish(worker, "restored")
        self.assertEqual(self.tracker.read_bytes(), edited)
        self.finish(self.start(tree=self.linked), "recovered")
        self.assertEqual(self.tracker.read_bytes(),
                         edited.replace(FIRST.draft("R1"), FIRST.delivered("R1")))

    @unittest.skipUnless(os.name == "posix", "POSIX unlinked file descriptor")
    def test_writes_to_old_descriptor_do_not_reach_the_replacement(self):
        with self.tracker.open("r+b", buffering=0) as editor:
            self.finish(self.start(), "recorded")
            editor.seek(0, os.SEEK_END)
            editor.write(b"Late in-place edit\n")
            os.fsync(editor.fileno())
            editor.seek(0)
            self.assertIn(b"Late in-place edit", editor.read())
            self.assertEqual(os.fstat(editor.fileno()).st_nlink, 0)
        self.assertNotIn(b"Late in-place edit", self.tracker.read_bytes())

    def test_changed_detail_before_or_after_tracker_is_never_acknowledged(self):
        first = self.start(pause="detail")
        self.pause(first, "detail")
        original = self.detail.read_bytes()
        edited = original.replace(b"H1", b"H2")
        self.detail.write_bytes(edited)
        self.finish(first, "conflict")
        self.assertEqual(self.detail.read_bytes(), edited)
        self.assertEqual(self.tracker.read_bytes(), self.initial)
        self.detail.write_bytes(original)
        retry = self.start(tree=self.linked, pause="tracker")
        self.pause(retry, "tracker")
        self.detail.unlink()
        self.finish(retry, "conflict")
        self.finish(self.start(), "conflict")
        self.assertFalse(self.detail.exists())

    def test_extra_action_cannot_borrow_an_existing_receipt(self):
        self.finish(self.start(), "recorded")
        self.tracker.write_bytes(self.tracker.read_bytes().replace(
            FIRST.draft("R2"), FIRST.delivered("R2")))
        before = self.snapshot()
        self.finish(self.start(tree=self.linked), "conflict")
        self.assertEqual(self.snapshot(), before)

    def test_prose_link_cannot_confirm_or_block_an_interrupted_receipt(self):
        self.interrupt("detail")
        self.tracker.write_bytes(self.initial + b"Investigate [C81](prs/17/published/C81.md)\n")
        before = self.snapshot()
        self.finish(self.start(replace(FIRST, comment=82)), "conflict")
        self.assertEqual(self.snapshot(), before)
        self.finish(self.start(), "recovered")
        self.finish(self.start(replace(FIRST, comment=82, findings=("R2",))), "recorded")
        self.finish(self.start(), "unchanged")

    def test_recovery_refuses_changed_action_or_scope(self):
        self.interrupt("detail")
        for changed, reason in (
            (self.initial.replace(b"R1 H1 draft", b"R1 closed"), "conflict"),
            (self.initial + b"- [x] PR 17 R1 closed\n", "conflict"),
            (self.initial.replace(TARGET.encode(), b"github.com/example/other"), "wrong scope"),
            (self.initial.replace(b"@alex", b"@mina"), "wrong scope"),
        ):
            self.tracker.write_bytes(changed)
            before = self.snapshot()
            self.finish(self.start(tree=self.linked), reason)
            self.assertEqual(self.snapshot(), before)
