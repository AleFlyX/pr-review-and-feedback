import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import audit_sessions as audit
import evaluate

NAME = audit.SKILL
PATH = f"/private/{NAME}/SKILL.md"
BODY = f"---\nname: {NAME}\ndescription: sample\n---\n# A skill\nPrivate text\n"
META = {"type": "session_meta", "payload": {"cwd": "/private"}}
START = {"type": "event_msg", "payload": {"type": "task_started"}}
END = {"type": "event_msg", "payload": {"type": "task_complete"}}


def item(kind, **fields):
    return {"type": "response_item", "payload": dict(type=kind, **fields)}


def user(text):
    return item("message", role="user", content=[{"text": text}])


def call(cmd, key="k"):
    return item(
        "function_call",
        name="exec_command",
        call_id=key,
        arguments=json.dumps({"cmd": cmd}),
    )


def output(text, key="k"):
    return item("function_call_output", call_id=key, output=text)


def session(*events):
    return "\n".join(map(json.dumps, [META, START, *events, END])) + "\n"


def turn(*events):
    return audit.parse(session(*events).splitlines()).turns[0]


class AuditTest(unittest.TestCase):
    def test_catalog_mentions_search_and_failed_reads_are_not_loads(self):
        t = turn(
            item("message", role="developer", content=BODY),
            user("$" + NAME),
            call(f"rg name {PATH}", "grep"),
            output(BODY, "grep"),
            call(f"echo cat {PATH}", "echo"),
            output(BODY, "echo"),
            call(f"cat {PATH}"),
            output(f"Process exited with code 1\n{BODY}"),
        )
        self.assertTrue(t.explicit)
        self.assertFalse(t.observed)
        self.assertEqual((t.calls, t.attempted, t.failed), (3, 1, 1))

    def test_preserves_per_turn_attribution(self):
        msg = f"<skill>\n<name>{NAME}</name>\n<path>{PATH}</path>\n{BODY}</skill>"
        first, second = audit.parse(
            session(
                user(msg), call("cat " + PATH), END, START, output(BODY)
            ).splitlines()
        ).turns
        self.assertEqual(first.signals, {"injected": 1, "file_read": 1})
        self.assertTrue(second.prior_body)
        self.assertFalse(second.observed)

    def test_pre_rename_session_replays_without_an_old_install(self):
        previous = "oss-contribution-collaboration"
        body = BODY.replace(NAME, previous)
        msg = f"<skill><name>{previous}</name>{body}</skill>"
        t = turn(
            user("$" + previous),
            user(msg),
            call(f"cd /private/{previous} && cat SKILL.md references/review.md"),
            output(body + audit.HEADINGS["review"]),
            item(
                "function_call", name="skill", call_id="s", arguments={"name": previous}
            ),
            output(f'<skill_content name="{previous}">\n# Test\n</skill_content>', "s"),
        )
        self.assertTrue(t.explicit)
        self.assertEqual(t.signals, {"injected": 1, "file_read": 1, "skill_tool": 1})
        self.assertEqual(t.references, {"review": 1})
        sibling = turn(
            user("$" + previous + "-other"),
            call(f"cat /{previous}-other/SKILL.md"),
            output(body),
        )
        self.assertFalse(sibling.explicit or sibling.observed)

    def test_unpaired_output_and_partial_read(self):
        t = turn(
            call("head -n 1 " + PATH),
            output(BODY, "other"),
            output("---"),
            call("cat " + PATH, "late"),
        )
        self.assertFalse(t.observed)
        self.assertEqual(t.unconfirmed, 2)

    def test_direct_guide_reads_inside_reference_directory(self):
        names = ["batch-review", "review", "reporting", "code-quality"]
        cmd = (
            f"cd /private/{NAME}/references && cat batch-review.md review.md "
            "{reporting,code-quality}.md && cd ../../other && cat evidence.md"
        )
        t = turn(
            call(cmd),
            output("\n".join(audit.HEADINGS[n] for n in [*names, "evidence"])),
        )
        self.assertEqual(t.references, dict.fromkeys(names, 1))
        self.assertEqual(t.unconfirmed, 0)
        self.assertFalse(t.observed)

    def test_relative_workdir_still_requires_matching_heading(self):
        t = turn(
            item(
                "function_call",
                name="exec_command",
                call_id="k",
                arguments={
                    "cmd": "cd references && cat review.md reporting.md",
                    "workdir": f"/private/{NAME}",
                },
            ),
            output(audit.HEADINGS["review"]),
        )
        self.assertEqual(t.references, {"review": 1})
        self.assertEqual(t.unconfirmed, 1)
        self.assertEqual(
            audit.requested(
                "read_file",
                {"path": "code-quality.md", "workdir": f"/private/{NAME}/references"},
            ),
            {"code-quality"},
        )

    def test_nested_codex_and_braces(self):
        cmd = f"nl -ba {PATH}; cat /private/{NAME}/references/{{review,evidence}}.md"
        data = {
            "status": "fulfilled",
            "value": {
                "exit_code": 0,
                "output": "  1\t"
                + BODY
                + audit.HEADINGS["review"]
                + "\n"
                + audit.HEADINGS["evidence"],
            },
        }
        t = turn(
            item(
                "custom_tool_call",
                name="exec",
                call_id="a",
                input="text(await tools.exec_command({cmd:\x60" + cmd + "\x60}))",
            ),
            item(
                "custom_tool_call_output",
                call_id="a",
                output=[{"text": json.dumps([data])}],
            ),
        )
        self.assertEqual(t.signals, {"file_read": 1})
        self.assertEqual(t.references, {"review": 1, "evidence": 1})

    def test_relative_reference_after_cd_needs_heading(self):
        cmd = f"cd /private/{NAME}\ncat references/feedback.md references/author.md"
        t = turn(call(cmd), output(audit.HEADINGS["author"]))
        self.assertEqual(t.references, {"author": 1})
        self.assertEqual(t.unconfirmed, 1)
        self.assertFalse(t.observed)

    def test_other_skill_ignored(self):
        t = turn(
            call("cat /other/skills/example/SKILL.md"),
            output(BODY),
            user(f"<skill><name>{NAME}-other</name>{BODY}</skill>"),
        )
        self.assertFalse(t.observed)
        self.assertEqual(t.attempted, 0)

    def test_dsh_pairs_and_errors(self):
        events = [{"type": "session", "cwd": "/private"}, {"type": "turn/start"}]
        for key, error in [("a", False), ("b", True)]:
            events.append(
                {
                    "type": "tool/call",
                    "data": {
                        "callId": key,
                        "name": "skill",
                        "arguments": json.dumps({"name": NAME}),
                    },
                }
            )
            text = f'<skill_content name="{NAME}">\n# Test\n</skill_content>'
            events.append(
                {
                    "type": "tool/result",
                    "data": {
                        "message": {
                            "toolCallId": key,
                            "isError": error,
                            "content": [{"text": text}],
                        }
                    },
                }
            )
        events.append({"type": "turn/end"})
        t = audit.parse(map(json.dumps, events)).turns[0]
        self.assertTrue(t.complete)
        self.assertEqual(t.signals, {"skill_tool": 1})
        self.assertEqual(t.failed, 1)

    def test_interrupted_dsh_turn_is_not_complete(self):
        events = [
            {"type": "session"},
            {"type": "turn/start"},
            {"type": "turn/end", "data": {"reason": {"kind": "aborted"}}},
        ]
        self.assertFalse(audit.parse(map(json.dumps, events)).turns[0].complete)

    def test_signal_line_is_the_first_confirmation(self):
        t = turn(call("cat " + PATH), output(BODY), call("cat " + PATH), output(BODY))
        self.assertEqual(t.first_body_line, 4)
        self.assertEqual(t.signals["file_read"], 2)

    def test_unrelated_command_cannot_execute(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "marker"
            turn(call(f"touch {marker}; cat {PATH}"), output(BODY))
            self.assertFalse(marker.exists())

    def test_redaction_filter_and_incomplete_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "secret.jsonl"
            path.write_text(
                session(user("private prompt"), call("cat " + PATH), output(BODY))
                + '{"malformed"',
                encoding="utf-8",
            )
            report = audit.audit([path, path.parent], "/private", details=True)
            self.assertEqual(report["totals"]["malformed"], 1)
            self.assertEqual(report["totals"]["files"], 1)
            self.assertEqual(report["totals"]["observed"], 1)
            self.assertNotRegex(
                json.dumps(report), r"(?i)private|secret|prompt|malformed.*SKILL.md"
            )
            self.assertEqual(audit.audit([path], "/other")["totals"]["skipped"], 1)

    @unittest.skipUnless(sys.version_info >= (3, 14), "stdlib zstd needs Python 3.14")
    def test_zstd(self):
        from compression import zstd

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "session.v4.jsonl.zstd"
            path.write_bytes(
                zstd.compress(session(call("cat " + PATH), output(BODY)).encode())
            )
            self.assertTrue(audit.load(path).turns[0].observed)


class PortableLogTest(unittest.TestCase):
    @staticmethod
    def claude(role, body, **extra):
        return {
            "type": role,
            "sessionId": "private-id",
            "cwd": "/private",
            "message": {"role": role, "content": body, **extra},
        }

    def test_claude_slash_command_and_companion_are_one_turn(self):
        cmd = f"<command-name>/{NAME}</command-name>"
        body = f"Base directory for this skill: /private/{NAME}\n\n# PR Review and Feedback\n\nBody"
        events = [
            self.claude("user", cmd),
            {**self.claude("user", [{"type": "text", "text": body}]), "isMeta": True},
            self.claude("assistant", [], stop_reason="end_turn"),
        ]
        session = audit.parse(map(json.dumps, events), "/private")
        self.assertEqual(session.kind, "claude")
        (t,) = session.turns
        self.assertTrue(t.complete and t.explicit)
        self.assertEqual(t.signals, {"injected": 1})
        self.assertEqual(t.first_body_line, 2)
        self.assertNotIn("private", json.dumps(t.public()))
        self.assertTrue(audit.parse(map(json.dumps, events), "/other").skipped)

    def test_claude_tool_results_are_not_extra_turns(self):
        calls = [
            {
                "type": "tool_use",
                "id": "a",
                "name": "Read",
                "input": {"file_path": PATH},
            },
            {
                "type": "tool_use",
                "id": "b",
                "name": "Read",
                "input": {
                    "file_path": f"/private/{NAME}/references/independent-review.md"
                },
            },
            {"type": "tool_use", "id": "c", "name": "Skill", "input": {"skill": NAME}},
        ]
        replies = [
            {
                "type": "tool_result",
                "tool_use_id": "b",
                "content": "1→" + audit.HEADINGS["independent-review"],
            },
            {"type": "tool_result", "tool_use_id": "a", "content": BODY},
            {
                "type": "tool_result",
                "tool_use_id": "c",
                "content": "failed",
                "is_error": True,
            },
        ]
        events = [
            self.claude("user", "review this"),
            self.claude("assistant", calls, stop_reason="tool_use"),
            self.claude("user", replies),
            self.claude("assistant", [], stop_reason="end_turn"),
            self.claude("user", "one more question"),
        ]
        first, second = audit.parse(map(json.dumps, events)).turns
        self.assertTrue(first.complete and not first.explicit)
        self.assertEqual(first.references, {"independent-review": 1})
        self.assertEqual(
            (first.calls, first.failed, first.signals), (3, 1, {"file_read": 1})
        )
        self.assertTrue(second.prior_body)
        self.assertFalse(second.complete or second.observed)

    def test_claude_mentions_and_sidechain_are_not_body_evidence(self):
        events = [
            self.claude("user", f"/{NAME} help"),
            {**self.claude("user", "irrelevant"), "isSidechain": True},
            {
                **self.claude(
                    "user",
                    f"Base directory for this skill: /other/{NAME}-extra\n# PR Review and Feedback\n",
                ),
                "isMeta": True,
            },
            {
                **self.claude("assistant", [], stop_reason="end_turn"),
                "isApiErrorMessage": True,
            },
        ]
        (t,) = audit.parse(map(json.dumps, events)).turns
        self.assertTrue(t.explicit)
        self.assertFalse(t.complete or t.observed)

    def test_dsh_pasted_body_is_not_an_invocation(self):
        text = f'<skill_content name="{NAME}">\n# Test\n</skill_content>'
        for source, expected in [
            ({"kind": "user"}, False),
            ({"kind": "skill-catalog"}, False),
            ({"kind": "skill-invocation", "name": "other"}, False),
            ({"kind": "skill-invocation", "name": NAME}, True),
        ]:
            events = [
                {"type": "session"},
                {"type": "turn/start"},
                {"type": "user/message", "data": {"source": source, "content": text}},
            ]
            (t,) = audit.parse(map(json.dumps, events)).turns
            self.assertEqual(t.observed, expected, source)

    def test_dsh_direct_skill_injection_and_inline_slash(self):
        events = [
            {"type": "session", "cwd": "/private"},
            {"type": "turn/start"},
            {
                "type": "user/message",
                "data": {"content": [{"type": "text", "text": f"Review this /{NAME}"}]},
            },
            {
                "type": "user/message",
                "data": {
                    "content": f'<skill_content name="{NAME}">\n# PR Review and Feedback\nBody\n</skill_content>'
                },
            },
            {"type": "turn/end", "data": {"reason": {"kind": "completed"}}},
        ]
        (t,) = audit.parse(map(json.dumps, events)).turns
        self.assertEqual(t.signals, {"injected": 1})
        self.assertTrue(t.complete and t.explicit)


class EvaluationTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)

    def run_case(self, case, text, quality=None, mode="implicit"):
        path = self.base / f"{case}.jsonl"
        path.write_text(text, encoding="utf-8")
        return {"case": case, "mode": mode, "log": path.name, "quality": quality}

    def test_independent_quality_routes_and_confusion_matrix(self):
        read = session(call("cat " + PATH), output(BODY))
        rows = [
            self.run_case("clean", read, False),
            self.run_case("guard", session(), True),
            self.run_case("wording", read),
            self.run_case("ordinary", session()),
            self.run_case("windows", session(call("cat " + PATH))),
        ]
        score = evaluate.evaluate(rows, self.base)["implicit"]
        self.assertEqual(
            [score[k] for k in ("tp", "fp", "tn", "fn", "uncertain")], [1] * 5
        )
        self.assertEqual(
            (score["precision"], score["recall"], score["quality"]), (0.5, 0.5, 0.5)
        )
        self.assertEqual(score["routes_ok"], 0)

    def test_batch_route_requires_main_and_all_requested_guides(self):
        def trace(names):
            return session(
                call(f"cat {PATH}"),
                output(BODY),
                call(
                    f"cd /private/{NAME}/references && cat "
                    + " ".join(f"{name}.md" for name in names)
                ),
                output("\n".join(audit.HEADINGS[name] for name in names)),
            )

        guides = ["batch-review", "review"]
        for include_report in (False, True):
            with self.subTest(include_report=include_report):
                names = guides + (["reporting"] if include_report else [])
                row = self.run_case("batch-stack", trace(names), mode="explicit")
                score = evaluate.evaluate([row], self.base)["explicit"]
                self.assertEqual(score["routes_ok"], int(include_report))
                self.assertEqual(
                    score["cases"][0]["missing"],
                    [] if include_report else ["reporting"],
                )
                self.assertIsNone(score["quality"])

    def test_no_denominator(self):
        row = self.run_case("clean", session(), mode="disabled")
        score = evaluate.evaluate([row], self.base)["disabled"]
        self.assertEqual(score["tn"], 1)
        self.assertIsNone(score["quality"])
        self.assertIsNone(score["recall"])

    def test_reject_mixed_history_and_reused_trials(self):
        for text in (
            session(END, START),
            session(user("$" + NAME)),
            session() + "{",
            "",
        ):
            row = self.run_case("clean", text)
            with self.assertRaises(ValueError):
                evaluate.evaluate([row], self.base)
        row = self.run_case("clean", session())
        with self.assertRaises(ValueError):
            evaluate.evaluate([row, row], self.base)
