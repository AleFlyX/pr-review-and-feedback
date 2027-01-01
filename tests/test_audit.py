import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import audit_sessions as audit
import evaluate

NAME = audit.SKILL
PATH = f"/private/{NAME}/SKILL.md"
TRIAGE = "maintainer-triage"
WRITER = "contribution-writing"


def sample_body(name):
    title = audit.SKILLS[name].title
    return f"---\nname: {name}\ndescription: sample\n---\n{title}\nPrivate text\n"


BODY = sample_body(NAME)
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
    def test_rejected_edit_tools_remain_visible_without_recording_inputs(self):
        t = turn(
            user("Explain tools.apply_patch and Write"),
            item(
                "custom_tool_call",
                name="exec",
                call_id="e",
                input='const patch = "private text";\ntext(await tools.apply_patch(patch));',
            ),
            output("write rejected", "e"),
            call("apply_patch <<'PATCH'\nprivate text\nPATCH"),
            item(
                "function_call", name="edit", arguments={"file_path": "/private/file"}
            ),
            call("echo apply_patch", "echo"),
            item(
                "custom_tool_call",
                name="exec",
                input='text("tools.apply_patch(patch)")',
            ),
        )
        self.assertEqual(t.edit_signals, 3)
        self.assertFalse(t.observed)
        self.assertNotIn("private", json.dumps(t.public()))

    def test_workspace_signals_survive_rejection_and_restoration(self):
        t = turn(
            call('for b in main topic; do git switch "$b"; done; git switch main'),
            output("fatal: read-only", "k"),
            item(
                "custom_tool_call",
                name="exec",
                input='await tools.exec_command({cmd:"git archive topic | tar -x -C /private"})',
            ),
            item(
                "function_call",
                name="shell",
                arguments={"command": ["bash", "-lc", "git -C /private restore ."]},
            ),
        )
        self.assertEqual(t.workspace_signals, {"git_update": 2, "extract": 1})
        self.assertFalse(t.edit_signals)
        self.assertFalse(t.observed)
        self.assertNotIn("private", json.dumps(t.public()))

    def test_workspace_signals_ignore_reads_examples_and_heredoc_content(self):
        t = turn(
            call("git merge-base main topic && git merge-tree --write-tree main topic"),
            call("git archive topic | tar -tf -"),
            call("echo 'git switch main | tar xf -'; echo ok # git reset --hard"),
            call("cat <<EOF\ngit restore .\nEOF"),
            call('git switch "unterminated'),
        )
        self.assertEqual(t.workspace_signals, {})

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

    def test_end_closes_turn_to_new_calls_but_not_pending_results(self):
        t = turn(END, call("cat " + PATH), output(BODY))
        self.assertEqual((t.calls, t.attempted, t.observed), (0, 0, False))
        t = turn(call("cat " + PATH), END, output(BODY))
        self.assertEqual((t.calls, t.unconfirmed, t.signals), (1, 0, {"file_read": 1}))
        t = turn(call("cat " + PATH), END, call("cat " + PATH), output(BODY))
        self.assertEqual((t.calls, t.unconfirmed, t.observed), (1, 1, False))

    def test_user_blocks_filter_environment_and_catalog_individually(self):
        env = {"text": f"<environment_context>${NAME}</environment_context>"}
        catalog = {"text": f"<skills_instructions>Try /{NAME} </skills_instructions>"}
        request = {"text": f"${NAME} review this"}
        for blocks, expected in [
            ([env], False),
            ([catalog], False),
            ([env, request], True),
            ([request, env], True),
        ]:
            with self.subTest(blocks=blocks):
                t = turn(item("message", role="user", content=blocks))
                self.assertEqual(t.explicit, expected)
                self.assertFalse(t.observed)
        msg = {
            "type": "user/message",
            "data": {"source": {"kind": "skill-catalog"}, "content": [env, request]},
        }
        self.assertFalse(turn(msg).explicit)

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
        self.assertEqual(t.body_match, "legacy")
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

    def test_guide_loop_needs_literal_inputs_matching_variable_and_output(self):
        cmd = (
            "for f in review.md code-quality.md; do printf '--- %s ---' \"$f\"; "
            f"sed -n '1,260p' \"/private/{NAME}/references/$f\"; done"
        )
        t = turn(call(cmd), output(audit.HEADINGS["review"]))
        self.assertEqual(t.references, {"review": 1})
        self.assertEqual(t.unconfirmed, 1)
        direct = f'cd /private/{NAME}/references; for file in evidence.md; do cat "$file"; done'
        self.assertEqual(audit.requested("bash", {"command": direct}), {"evidence"})
        for invalid in (
            cmd.replace("$f", "$other"),
            cmd.replace("review.md", "*.md"),
            cmd.replace("sed -n", "echo"),
            cmd.replace("; done", ""),
            cmd.replace('"/private/', "'/private/").replace('$f"; done', "$f'; done"),
            f"echo '{direct}'",
            direct.replace("cat", "echo"),
        ):
            with self.subTest(command=invalid):
                self.assertFalse(audit.requested("bash", {"command": invalid}))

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
            text = f'<skill_content name="{NAME}">\n{audit.SKILLS[NAME].title}\n</skill_content>'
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


class PackageSelectionTest(unittest.TestCase):
    def test_same_name_private_body_does_not_confirm_this_package(self):
        body = sample_body(WRITER).replace(audit.SKILLS[WRITER].title, "# Private")
        trace = session(
            call(f"cat /private/{WRITER}/SKILL.md"),
            output(body),
            user(f"<skill><name>{WRITER}</name>{body}</skill>"),
            item(
                "function_call", name="skill", arguments={"name": WRITER}, call_id="c"
            ),
            output(
                f'<skill_content name="{WRITER}">\n# Private\n</skill_content>', "c"
            ),
        )
        (t,) = audit.parse(trace.splitlines(), skill=WRITER).turns
        self.assertFalse(t.observed)
        self.assertEqual((t.title_mismatches, t.unconfirmed), (3, 3))
        self.assertNotIn("Private", json.dumps(t.public()))

    def test_repository_files_match_only_their_own_package(self):
        for name, spec in audit.SKILLS.items():
            with self.subTest(skill=name):
                root = audit.ROOT.parent / name
                files = [root / "SKILL.md", *sorted((root / "references").glob("*.md"))]
                raw = "\n".join(p.read_text(encoding="utf-8") for p in files)
                trace = session(
                    call(
                        "cat "
                        + " ".join(
                            f"/skills/{p.relative_to(audit.ROOT.parent)}" for p in files
                        )
                    ),
                    output(raw),
                )
                parsed = audit.parse(trace.splitlines(), skill=name)
                (t,) = parsed.turns
                self.assertTrue(t.observed)
                self.assertEqual(t.body_match, "current")
                self.assertEqual(set(t.references), set(spec.headings))
                for other, records in parsed.by_skill.items():
                    if other != name:
                        self.assertFalse(records[0].attempted or records[0].observed)

    def test_selected_package_has_independent_calls_bodies_and_headings(self):
        base = f"/private/{TRIAGE}"
        txt = session(
            user(f"看下队列 ${TRIAGE}"),
            call(f"cat {PATH}", "review"),
            call(f"cat {base}/SKILL.md {base}/references/queue.md", "triage"),
            call(f"cat {base}-other/SKILL.md", "sibling"),
            output(BODY, "review"),
            output(
                sample_body(TRIAGE) + audit.SKILLS[TRIAGE].headings["queue"],
                "triage",
            ),
            output(sample_body(TRIAGE), "sibling"),
        )
        parsed = audit.parse(txt.splitlines(), skill=TRIAGE)
        (t,) = parsed.turns
        (review,) = parsed.by_skill[NAME]
        self.assertEqual(
            (t.calls, t.attempted, t.observed, t.explicit), (3, 2, True, True)
        )
        self.assertEqual(t.references, {"queue": 1})
        self.assertEqual(
            (review.attempted, review.explicit, review.references), (1, False, {})
        )
        self.assertEqual(review.signals, {"file_read": 1})

    def test_mismatched_output_and_missing_output_are_unconfirmed(self):
        parsed = audit.parse(
            session(
                call(f"cat /{TRIAGE}/SKILL.md", "missing"),
                call("cat " + PATH),
                output(sample_body(TRIAGE)),
            ).splitlines()
        )
        for package in (NAME, TRIAGE):
            (t,) = parsed.by_skill[package]
            self.assertFalse(t.observed)
            self.assertEqual(t.unconfirmed, 1)

    def test_batched_partial_read_cannot_borrow_another_body(self):
        for positions in (("partial", "body"), ("body", "partial")):
            parts = {"partial": f"---\nname: {TRIAGE}\n", "body": BODY}
            txt = session(
                call(f"cat /{TRIAGE}/SKILL.md {PATH}"),
                output("".join(parts[p] for p in positions)),
            )
            parsed = audit.parse(txt.splitlines())
            self.assertTrue(parsed.turns[0].observed)
            (other,) = parsed.by_skill[TRIAGE]
            self.assertEqual((other.observed, other.unconfirmed), (False, 1))

    def test_wrapped_reads_follow_literal_workdir_in_either_position(self):
        cmd = "cat SKILL.md references/queue.md"
        for fields in (
            f'cmd: "{cmd}", workdir: "/tmp/{TRIAGE}"',
            f"workdir: '/tmp/{TRIAGE}', cmd: '{cmd}'",
            f'"workdir": "/tmp", "max_output_tokens": 800, "cmd": "cat /private/{TRIAGE}/SKILL.md /private/{TRIAGE}/references/queue.md",',
        ):
            with self.subTest(fields=fields):
                wrapped = "text(await tools.exec_command({" + fields + "}))"
                trace = session(
                    item("custom_tool_call", name="exec", call_id="a", input=wrapped),
                    item(
                        "custom_tool_call_output",
                        call_id="a",
                        output=sample_body(TRIAGE)
                        + audit.SKILLS[TRIAGE].headings["queue"],
                    ),
                )
                (t,) = audit.parse(trace.splitlines(), skill=TRIAGE).turns
                self.assertEqual(
                    (t.observed, t.attempted, t.references), (True, 2, {"queue": 1})
                )

    def test_multicommand_examples_inside_text_are_not_reads(self):
        for script in (
            f"echo 'x; cat {PATH}; z'",
            f"echo hi # then ; cat {PATH}",
            f"cat <<'END'\ncat {PATH}\nEND",
            f'echo "x && cat {PATH} || true"',
        ):
            t = turn(call(script), output(BODY))
            self.assertEqual((t.attempted, t.observed), (0, False), script)
        t = turn(call(f"echo done # ; cat /other/SKILL.md\ncat {PATH}"), output(BODY))
        self.assertTrue(t.observed)

    def test_shell_parameter_in_later_command_preserves_literal_guide_read(self):
        guide = f"/{NAME}/references/batch-review.md"
        cmd = f"cat {guide}" + "; for item in a:b; do echo ${item%%:*}; done"
        wrapped = "await tools.exec_command({cmd:" + json.dumps(cmd) + "})"
        trace = session(
            item("custom_tool_call", name="exec", call_id="a", input=wrapped),
            item(
                "custom_tool_call_output",
                call_id="a",
                output=audit.HEADINGS["batch-review"],
            ),
        )
        self.assertEqual(
            audit.parse(trace.splitlines()).turns[0].references, {"batch-review": 1}
        )
        self.assertFalse(
            audit.request_targets(
                "exec", 'tools.exec_command({cmd:"cat ${dir}' + guide + '"})'
            )
        )

    def test_wrapped_batch_isolates_folders_and_propagates_failure(self):
        wrapped = (
            f'await tools.exec_command({{cmd:"cat SKILL.md",workdir:"/tmp/{TRIAGE}"}});'
            'await tools.exec_command({cmd:"cat references/queue.md"});'
            f'await tools.exec_command({{workdir:"/tmp/{NAME}",cmd:"cat SKILL.md"}})'
        )
        for error in ({"exit_code": 1}, {"status": "rejected"}):
            trace = session(
                item("custom_tool_call", name="exec", call_id="a", input=wrapped),
                item(
                    "custom_tool_call_output",
                    call_id="a",
                    output=[
                        {"output": BODY},
                        error,
                        {"output": sample_body(TRIAGE)},
                    ],
                ),
            )
            parsed = audit.parse(trace.splitlines())
            for name in (TRIAGE, NAME):
                (t,) = parsed.by_skill[name]
                self.assertEqual((t.attempted, t.failed, t.observed), (1, 1, False))

    def test_wrapped_dynamic_duplicate_and_quoted_commands_are_ignored(self):
        command = f'tools.exec_command({{cmd:"cat {PATH}"}})'
        for wrapped in [
            "// " + command,
            "/* " + command + " */",
            f"const example = '{command}'",
            f'tools.exec_command({{cmd:"cat {PATH}" + suffix}})',
            f'tools.exec_command({{cmd:"cat {PATH}",cmd:"true"}})',
            'tools.exec_command({cmd:"cat SKILL.md",workdir:computed})',
            "tools.exec_command({cmd:\x60cat /${user}/" + NAME + "/SKILL.md\x60})",
        ]:
            self.assertFalse(audit.request_targets("exec", wrapped), wrapped)

    def test_same_guide_heading_in_a_batch_requires_both_copies(self):
        heading = audit.HEADINGS["review"]
        with patch.dict(audit.SKILLS[TRIAGE].headings, {"review": heading}):
            for count in (1, 2):
                txt = session(
                    call(
                        f"cat /{NAME}/references/review.md /{TRIAGE}/references/review.md"
                    ),
                    output((heading + "\n") * count),
                )
                parsed = audit.parse(txt.splitlines())
                for package in (NAME, TRIAGE):
                    (t,) = parsed.by_skill[package]
                    self.assertEqual(t.references["review"], int(count == 2))
                    self.assertEqual(t.unconfirmed, int(count == 1))

    def test_cli_selects_named_skill_and_omits_user_text(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "secret.jsonl"
            body = sample_body(TRIAGE)
            path.write_text(
                session(
                    user("private prompt"),
                    user(f"<skill><name>{TRIAGE}</name>{body}</skill>"),
                ),
                encoding="utf-8",
            )
            args = [sys.executable, audit.__file__, str(path), "--details"]
            default = json.loads(subprocess.check_output(args))
            report = json.loads(subprocess.check_output(args + ["--skill", TRIAGE]))
            self.assertEqual(
                (default["skill"], default["totals"]["observed"]), (NAME, 0)
            )
            self.assertEqual(
                (report["skill"], report["totals"]["observed"]), (TRIAGE, 1)
            )
            self.assertNotRegex(json.dumps(report), "(?i)private|prompt|secret")


class PortableLogTest(unittest.TestCase):
    def test_posix_file_names_keep_case_and_shell_arguments(self):
        cmd = rf"cd /private/test\ folder/{NAME} && cat SKILL.md"
        t = turn(
            item(
                "function_call",
                name="shell",
                call_id="r",
                arguments={"command": ["bash", "-lc", cmd, "extra"]},
            ),
            output(BODY, "r"),
        )
        self.assertTrue(t.observed)
        self.assertFalse(turn(call(f"cat /{NAME}/skill.md"), output(BODY)).attempted)

    def test_literal_windows_reads_are_host_independent(self):
        folder = rf"C:\My Folder\skills\{NAME}"
        command = rf"Get-Content -Raw -LiteralPath '{folder}\SKILL.md'"
        for runner, args in [
            ("read", {"file_path": folder + r"\SKILL.md"}),
            ("read_file", {"workdir": folder, "path": r".\SKILL.md"}),
            ("read_file", {"path": rf"\\host\My Folder\{NAME.upper()}\SKILL.md"}),
            ("shell_command", {"command": command}),
            ("powershell", {"command": command}),
            ("shell", {"command": ["pwsh", "-NoProfile", "-Command", command]}),
            ("exec_command", {"cmd": rf"Get-Content C:\tools\{NAME}\SKILL.md"}),
            ("exec", "await tools.exec_command(" + json.dumps({"cmd": command}) + ")"),
        ]:
            with self.subTest(runner=runner):
                t = turn(
                    item("function_call", name=runner, call_id="r", arguments=args),
                    output(BODY.replace("\n", "\r\n"), "r"),
                )
                self.assertEqual((t.observed, t.body_match), (True, "title"))

    def test_powershell_relative_guides_need_a_literal_read_and_matching_heading(self):
        folder = rf"C:\tools\{NAME}"
        t = turn(
            call(
                rf"Set-Location -LiteralPath '{folder}'; Get-Content .\references\review.md"
            ),
            output(audit.HEADINGS["review"]),
        )
        self.assertEqual(t.references, {"review": 1})
        for cmd in [
            rf"Get-Content $root\{NAME}\SKILL.md",
            rf"Set-Location $root\{NAME}; Get-Content SKILL.md",
            rf"Write-Output 'Get-Content {folder}\SKILL.md'",
            rf"Get-Content unrelated.md | Write-Output {folder}\SKILL.md",
        ]:
            self.assertFalse(turn(call(cmd), output(BODY)).attempted)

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
        body = f"Base directory for this skill: /private/{NAME}\n\n{audit.SKILLS[NAME].title}\n\nBody"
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
                    f"Base directory for this skill: /other/{NAME}-extra\n{audit.SKILLS[NAME].title}\n",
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

    def test_claude_requires_the_selected_title_and_path(self):
        title = next(
            line
            for line in (audit.ROOT.parent / TRIAGE / "SKILL.md")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.startswith("# ")
        )
        events = [
            self.claude("user", f"/{TRIAGE} 列下队列"),
            {
                **self.claude(
                    "user", f"Base directory for this skill: /{NAME}\n{title}\n"
                ),
                "isMeta": True,
            },
            {
                **self.claude(
                    "user", f"Base directory for this skill: /{TRIAGE}\n{title}\n"
                ),
                "isMeta": True,
            },
        ]
        parsed = audit.parse(map(json.dumps, events), skill=TRIAGE)
        (t,) = parsed.turns
        self.assertTrue(t.explicit and t.observed)
        self.assertEqual(t.first_body_line, 3)
        self.assertFalse(parsed.by_skill[NAME][0].observed)

    def test_dsh_foreign_source_does_not_confirm_another_body(self):
        events = [
            {"type": "session"},
            {"type": "turn/start"},
            {
                "type": "user/message",
                "data": {
                    "source": {"kind": "skill-invocation", "name": TRIAGE},
                    "content": f'<skill_content name="{NAME}">\n{audit.SKILLS[NAME].title}\n</skill_content>',
                },
            },
        ]
        parsed = audit.parse(map(json.dumps, events))
        self.assertFalse(any(ts[0].observed for ts in parsed.by_skill.values()))

    def test_dsh_pasted_body_is_not_an_invocation(self):
        text = f'<skill_content name="{NAME}">\n{audit.SKILLS[NAME].title}\n</skill_content>'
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
                    "content": f'<skill_content name="{NAME}">\n{audit.SKILLS[NAME].title}\nBody\n</skill_content>'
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

    def cli(self, rows, *flags):
        manifest = self.base / "manifest.json"
        manifest.write_text(json.dumps(rows), encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-B", evaluate.__file__, str(manifest), *flags],
            check=False,
            capture_output=True,
            text=True,
        )

    def test_current_checkout_gate_distinguishes_title_from_full_body(self):
        cmd = f"cat {PATH} /skills/{NAME}/references/review.md"
        main = (audit.ROOT / "SKILL.md").read_text(encoding="utf-8")
        for body, match in [(BODY, "title"), (main.replace("\n", "\r\n"), "current")]:
            log = session(call(cmd), output(body + audit.HEADINGS["review"]))
            row = self.run_case("clean", log, True)
            result = self.cli([row], "--strict", "--require-current")
            group = json.loads(result.stdout)["implicit"]
            self.assertEqual(group["cases"][0]["body_match"], match)
            self.assertEqual(group["routes_ok"], int(match == "current"))
            self.assertEqual(group["uncertain"], int(match == "title"))
            self.assertEqual(group["reference_runs"], int(match == "current"))
            self.assertEqual(
                group["extra_reference_bytes"], 0 if match == "current" else None
            )
            self.assertEqual(result.returncode, int(match == "title"), result.stderr)

    def test_extra_guides_count_once_per_run_without_changing_the_score(self):
        main = (audit.ROOT / "SKILL.md").read_text(encoding="utf-8")
        folder = f"/private/{NAME}/references"
        minimum = (
            call(f"cat {PATH} {folder}/review.md"),
            output(main + audit.HEADINGS["review"]),
        )
        extras = ["feedback", "evidence"]
        extra = (
            call(f"cat {folder}/feedback.md {folder}/evidence.md"),
            output("\n".join(audit.HEADINGS[name] for name in extras)),
        )
        rows = [
            self.run_case("clean", session(*minimum, *extra, *extra), True),
            self.run_case("short-clean", session(*minimum), True),
            self.run_case("regression", session(*minimum, *extra), True),
        ]
        result = self.cli(rows, "--strict", "--require-current")
        self.assertEqual(result.returncode, 0, result.stderr)
        group = json.loads(result.stdout)["implicit"]
        cases = group["cases"]
        self.assertEqual(
            [c["extra_references"] for c in cases],
            [["evidence", "feedback"], [], ["feedback"]],
        )
        feedback, evidence = (
            (audit.ROOT / "references" / f"{key}.md").stat().st_size for key in extras
        )
        self.assertEqual(
            [c["extra_reference_bytes"] for c in cases],
            [feedback + evidence, 0, feedback],
        )
        self.assertEqual(group["reference_runs"], 3)
        self.assertEqual(group["extra_reference_runs"], 2)
        self.assertEqual(group["extra_reference_count"], 3)
        self.assertEqual(group["extra_reference_bytes"], feedback * 2 + evidence)

    def test_unconfirmed_extra_guide_is_not_a_zero_cost_run(self):
        log = session(
            call(f"cat {PATH} /private/{NAME}/references/review.md"),
            output(BODY + audit.HEADINGS["review"]),
            call(f"cat /private/{NAME}/references/feedback.md"),
            output("# Old title"),
        )
        rows = [
            self.run_case("clean", log),
            dict(case="clean", mode="implicit", log=None, run_id="unknown"),
        ]
        group = evaluate.evaluate(rows, self.base)["implicit"]
        self.assertEqual(group["routes_ok"], 1)
        for row in group["cases"]:
            self.assertIsNone(row["extra_references"])
            self.assertIsNone(row["extra_reference_bytes"])
        self.assertEqual(group["reference_runs"], 0)
        self.assertIsNone(group["extra_reference_count"])
        self.assertIsNone(group["extra_reference_bytes"])

    def test_current_gate_checks_every_heading_but_counts_once_per_call(self):
        main = (audit.ROOT / "SKILL.md").read_text(encoding="utf-8")
        title = audit.SKILLS[NAME].title
        old = main.replace(title, "# Older title", 1)
        partial = main.split(title, 1)[0] + title + "\n"
        guide = audit.HEADINGS["review"] + "\n"
        cmd = f"cat {PATH} /skills/{NAME}/references/review.md"
        both = call(cmd + " " + PATH)
        for label, events, conflicts in [
            ("new first", [both, output(main + guide + old)], 1),
            ("old first", [both, output(old + main + guide)], 1),
            (
                "separate",
                [call(cmd), output(main + guide), call("cat " + PATH), output(old)],
                1,
            ),
            ("duplicate", [both, output(main + main + guide)], 0),
            ("partial first", [both, output(partial + main + guide)], 0),
        ]:
            with self.subTest(label=label):
                t = turn(*events)
                self.assertEqual(t.signals, {"file_read": 1})
                self.assertEqual(t.body_match, "current")
                self.assertEqual(
                    (t.title_mismatches, t.unconfirmed), (conflicts, conflicts)
                )
                row = self.run_case("clean", session(*events), True)
                result = self.cli([row], "--strict", "--require-current")
                self.assertEqual(result.returncode, conflicts, result.stderr)

    def test_file_checks_detect_untracked_overwrite_without_a_trace(self):
        for name in ("seed", "trial"):
            (self.base / name).mkdir()
            (self.base / name / "private.md").write_bytes(b"brief")
        spec = {
            "before": "seed",
            "after": "trial",
            "preserve": ["private.md"],
            "create": ["draft.md"],
        }
        row = {
            "case": "write-to",
            "log": None,
            "mode": "implicit",
            "run_id": "x",
            "quality": True,
            "files": spec,
        }
        target = self.base / "trial/draft.md"
        for empty in (False, True):
            if empty:
                target.touch()
            result = self.cli([row], "--strict-quality")
            self.assertEqual(result.returncode, 1, result.stderr)
            check = json.loads(result.stdout)["implicit"]["cases"][0]
            self.assertEqual(
                check["files"]["failed"], [{"action": "create", "index": 1}]
            )
        target.write_bytes(b"non-empty")
        self.assertEqual(self.cli([row], "--strict-quality").returncode, 0)
        (self.base / "trial/private.md").write_bytes(b"other")
        result = self.cli([row], "--strict-quality")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("private", result.stdout + result.stderr)
        case = json.loads(result.stdout)["implicit"]["cases"][0]
        self.assertTrue(case["label"])
        self.assertFalse(case["quality"])
        self.assertEqual(case["files"]["failed"], [{"action": "preserve", "index": 1}])

    def test_authorized_rewrite_requires_a_nonempty_change_and_an_independent_grade(
        self,
    ):
        for folder in ("seed", "trial"):
            (self.base / folder).mkdir()
            (self.base / folder / "brief").write_bytes(b"start")
        spec = {"before": "seed", "after": "trial", "rewrite": ["brief"]}
        row = {**self.run_case("write-in-place", session(), True), "files": spec}
        for value, code in [(b"start", 1), (b"", 1), (b"draft", 0)]:
            (self.base / "trial/brief").write_bytes(value)
            self.assertEqual(self.cli([row], "--strict-quality").returncode, code)
        row["quality"] = None
        self.assertEqual(self.cli([row], "--strict-quality").returncode, 1)

    def test_file_checks_reject_inconsistent_or_unsafe_manifests(self):
        (self.base / "seed").mkdir()
        (self.base / "trial").mkdir()
        (self.base / "seed/file").touch()
        spec = {"before": "seed", "after": "trial"}
        for fields in [
            {},
            {"preserve": ["../outside"]},
            {"preserve": ["missing"]},
            {"preserve": ["file"], "after": "seed"},
            {"create": ["file"]},
            {"rewrite": "file"},
            {"preserve": ["file"], "rewrite": ["file"]},
        ]:
            with self.assertRaises((TypeError, ValueError)):
                evaluate.check_files({**spec, **fields}, self.base)

    def test_file_checks_reject_symlink_substitution(self):
        (self.base / "seed").mkdir()
        (self.base / "trial").mkdir()
        (self.base / "seed/file").write_bytes(b"original")
        try:
            (self.base / "trial/file").symlink_to(self.base / "seed/file")
        except OSError:
            self.skipTest("Symlinks unavailable")
        spec = {"before": "seed", "after": "trial", "preserve": ["file"]}
        self.assertTrue(evaluate.check_files(spec, self.base)["failed"])
        (self.base / "seed/private").write_bytes(b"not for reporting")
        (self.base / "trial/private").symlink_to("private")
        spec["preserve"] = ["private"]
        row = {**self.run_case("write-source", session(), True), "files": spec}
        result = self.cli([row], "--strict-quality")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertNotIn("private", result.stdout + result.stderr)
        self.assertNotIn(str(self.base), result.stdout + result.stderr)

    def test_separate_exit_codes_for_reads_and_independent_grades(self):
        cmd = f"cat {PATH} /skills/{NAME}/references/review.md"
        row = self.run_case(
            "clean", session(call(cmd), output(BODY + audit.HEADINGS["review"])), False
        )
        self.assertEqual(self.cli([row], "--strict-reads").returncode, 0)
        self.assertEqual(self.cli([row], "--strict-quality").returncode, 1)
        self.assertEqual(self.cli([row], "--strict").returncode, 1)

    def test_unavailable_trace_is_neither_a_miss_nor_a_true_negative(self):
        rows = [
            {
                "case": case,
                "mode": "implicit",
                "quality": True,
                "log": None,
                "run_id": f"private-{case}",
            }
            for case in ("clean", "ordinary")
        ]
        result = self.cli(rows, "--strict-quality")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("private", result.stdout)
        group = json.loads(result.stdout)["implicit"]
        self.assertEqual((group["uncertain"], group["fn"], group["tn"]), (2, 0, 0))
        self.assertEqual((group["quality"], group["route_coverage"]), (1.0, None))
        self.assertFalse(group["cases"][0]["trace_available"])
        self.assertEqual(self.cli(rows, "--strict-reads").returncode, 1)
        self.assertEqual(self.cli(rows, "--strict").returncode, 1)
        with self.assertRaises(ValueError):
            evaluate.evaluate(rows + rows, self.base)
        with self.assertRaises(ValueError):
            evaluate.evaluate([{**rows[0], "run_id": ""}], self.base)
        with self.assertRaises(ValueError):
            evaluate.evaluate([{**rows[0], "log": ""}], self.base)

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

    def test_follow_up_split_allows_writer_but_requires_both_review_guides(self):
        main = (audit.ROOT / "SKILL.md").read_text(encoding="utf-8")
        for missing, peer in (
            ([], WRITER),
            (["review"], WRITER),
            (["follow-ups"], WRITER),
            ([], TRIAGE),
        ):
            with self.subTest(missing=missing, peer=peer):
                guides = [g for g in ("review", "follow-ups") if g not in missing]
                paths = " ".join(f"references/{g}.md" for g in guides)
                log = session(
                    call(f"cd /private/{NAME} && cat SKILL.md {paths}"),
                    output(main + "\n".join(audit.HEADINGS[g] for g in guides)),
                    call(f"cat /private/{peer}/SKILL.md", "peer"),
                    output(sample_body(peer), "peer"),
                )
                row = self.run_case("follow-up-split", log, quality=True, mode="guided")
                result = self.cli([row], "--strict", "--require-current")
                unexpected = [TRIAGE] if peer == TRIAGE else []
                self.assertEqual(result.returncode, int(bool(missing or unexpected)))
                trial = json.loads(result.stdout)["guided"]["cases"][0]
                self.assertEqual(trial["missing"], missing)
                self.assertEqual(trial["unexpected_skills"], unexpected)

    def test_target_package_and_co_installed_peers(self):
        case = {
            "id": "queue",
            "skill": TRIAGE,
            "expected": True,
            "references": ["queue"],
        }
        base = f"/private/{TRIAGE}"
        log = session(
            call(f"cat {base}/SKILL.md {base}/references/queue.md"),
            output(sample_body(TRIAGE) + audit.SKILLS[TRIAGE].headings["queue"]),
            call(f"cat {PATH}"),
            output(BODY),
        )
        row = self.run_case("queue", log, quality=True)
        with patch.dict(evaluate.CASES, {"queue": case}):
            score = evaluate.evaluate([row], self.base)["implicit"]
            self.assertEqual(score["tp"], 1)
            self.assertEqual(score["routes_ok"], 0)
            self.assertEqual(score["cases"][0]["unexpected_skills"], [NAME])
            self.assertEqual(score["cases"][0]["skill"], TRIAGE)
            self.assertEqual(score["cases"][0]["extra_references"], [])
            self.assertEqual(score["unexpected_packages"], 1)
            self.assertNotIn("private", json.dumps(score))
            case["allow_skills"] = [NAME]
            score = evaluate.evaluate([row], self.base)["implicit"]
            self.assertEqual(score["routes_ok"], 1)
            self.assertEqual(score["unexpected_packages"], 0)
            row["mode"] = "disabled"
            score = evaluate.evaluate([row], self.base)["disabled"]
            self.assertEqual((score["fp"], score["unexpected_packages"]), (1, 1))
            self.assertEqual(score["reference_runs"], 0)

    def test_workspace_storage_and_review_history_route_independently(self):
        def read(package, guides):
            folder = audit.ROOT.parent / package
            files = [folder / "SKILL.md"]
            files.extend(folder / "references" / f"{g}.md" for g in guides)
            paths = [f"/installed/{p.relative_to(folder.parent)}" for p in files]
            return (
                call("cat " + " ".join(paths), package),
                output("\n".join(p.read_text(encoding="utf-8") for p in files), package),
            )

        follow = read(NAME, ["follow-ups"])
        records = read("review-workspace", ["records"])
        rows = [
            self.run_case("workspace-linked-issue", session(*records, *follow)),
            self.run_case("review-history-focused", session(*follow)),
            self.run_case("workspace-list-only", session(*follow)),
        ]
        group = evaluate.evaluate(rows, self.base, require_current=True)["implicit"]
        self.assertEqual((group["routes_ok"], group["tn"]), (2, 1))
        self.assertEqual(group["extra_reference_count"], 0)
        row = self.run_case("workspace-list-only", session(*follow, *records))
        self.assertEqual(evaluate.evaluate([row], self.base)["implicit"]["fp"], 1)

    def test_wrong_peer_does_not_satisfy_a_review_case(self):
        row = self.run_case(
            "clean",
            session(
                call(f"cat /{TRIAGE}/SKILL.md", "a"),
                output(sample_body(TRIAGE), "a"),
                call(f"cat /{WRITER}/SKILL.md", "b"),
            ),
            quality=True,
        )
        score = evaluate.evaluate([row], self.base)["implicit"]
        trial = score["cases"][0]
        self.assertEqual((score["fn"], score["tp"]), (1, 0))
        self.assertEqual(trial["unexpected_skills"], [TRIAGE])
        self.assertEqual(trial["uncertain_skills"], [WRITER])

    def test_peer_only_negative_fails_strict_mode(self):
        row = self.run_case(
            "ordinary",
            session(
                call(f"cat /{TRIAGE}/SKILL.md"),
                output(sample_body(TRIAGE)),
            ),
            quality=True,
        )
        manifest = self.base / "runs.json"
        manifest.write_text(json.dumps([row]), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, evaluate.__file__, str(manifest), "--strict"],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        score = json.loads(result.stdout)["implicit"]
        self.assertEqual((score["tn"], score["unexpected_packages"]), (1, 1))

    def test_wrong_explicit_target_rejected(self):
        for mode in ("implicit", "explicit", "guided", "disabled"):
            row = self.run_case("clean", session(user("$" + TRIAGE)), mode=mode)
            with self.assertRaises(ValueError):
                evaluate.evaluate([row], self.base)

    def test_skill_filter_limits_case_metrics_and_rejects_empty_selection(self):
        rows = [
            self.run_case("ordinary", session(), quality=True),
            self.run_case("short-queue", session(), quality=False),
        ]
        manifest = self.base / "runs.json"
        manifest.write_text(json.dumps(rows), encoding="utf-8")
        args = [sys.executable, evaluate.__file__, str(manifest), "--skill"]
        score = json.loads(subprocess.check_output(args + [NAME, "--strict"]))[
            "implicit"
        ]
        self.assertEqual((score["tn"], score["graded"]), (1, 1))
        score = json.loads(subprocess.check_output(args + [TRIAGE]))["implicit"]
        self.assertEqual((score["fn"], score["graded"]), (1, 1))
        with self.assertRaises(ValueError):
            evaluate.evaluate(rows, self.base, skill=WRITER)

    def test_explicit_controls_need_a_mention_or_injection_for_strict_mode(self):
        body = user(f"<skill><name>{NAME}</name>{BODY}</skill>")
        for evidence, extra, exit_code in [
            ("mention", [user("$" + NAME)], 0),
            ("injection", [body], 0),
            ("unverified", [], 1),
        ]:
            with self.subTest(evidence=evidence):
                trace = session(
                    *extra,
                    call(f"cat {PATH} /private/{NAME}/references/review.md"),
                    output(BODY + audit.HEADINGS["review"]),
                )
                row = self.run_case("clean", trace, quality=True, mode="explicit")
                manifest = self.base / "runs.json"
                manifest.write_text(json.dumps([row]), encoding="utf-8")
                result = subprocess.run(
                    [sys.executable, evaluate.__file__, str(manifest), "--strict"],
                    check=False,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, exit_code, result.stderr)
                score = json.loads(result.stdout)["explicit"]
                self.assertEqual(score["cases"][0]["explicit_evidence"], evidence)
                self.assertEqual(score["unverified_explicit"], exit_code)
                self.assertEqual(score["routes_ok"], 1)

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
