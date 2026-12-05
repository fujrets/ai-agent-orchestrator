import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.temp = Path(directory.name)
        self.report = self.temp / "report.json"
        self.note = self.temp / "note.md"
        self.env = dict(os.environ)
        self.env.pop("ORCHESTRATOR_MAX_CREDITS", None)

    def command(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "orchestrator", *map(str, args)],
            cwd=ROOT, env=self.env, capture_output=True, text=True, timeout=10,
        )

    def run_fixture(self, task="examples/release-note.json"):
        return self.command(
            "run", "--config", "examples/policy.json", "--task", task, "--out", self.report,
        )

    def export(self, digest):
        return self.command(
            "export-note", "--report", self.report, "--approve-sha256", digest, "--out", self.note,
        )

    def test_preview_and_export_share_the_same_bytes(self):
        self.assertEqual(self.run_fixture("examples/release-note.ja.json").returncode, 0)
        preview = self.command("preview-note", "--report", self.report)
        self.assertEqual(preview.returncode, 0)
        digest = hashlib.sha256(self.report.read_bytes()).hexdigest()
        self.assertIn(digest, preview.stdout)
        self.assertEqual(self.export(digest).returncode, 0)
        self.assertEqual(self.note.read_text(encoding="utf-8"), preview.stdout)
        self.assertIn("リリースノート", preview.stdout)

    def test_changed_report_requires_new_approval(self):
        self.assertEqual(self.run_fixture().returncode, 0)
        raw = self.report.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        self.report.write_bytes(raw + b"\n")
        self.assertEqual(self.export(digest).returncode, 1)
        self.assertFalse(self.note.exists())

    def test_structurally_invalid_report_is_rejected_even_with_matching_digest(self):
        self.assertEqual(self.run_fixture().returncode, 0)
        report = json.loads(self.report.read_bytes())
        report["attempts"][-1]["provider"] = report["attempts"][-2]["provider"]
        raw = json.dumps(report).encode("utf-8")
        self.report.write_bytes(raw)
        self.assertEqual(self.export(hashlib.sha256(raw).hexdigest()).returncode, 1)
        self.assertFalse(self.note.exists())

    def test_inconsistent_credit_total_is_rejected(self):
        self.assertEqual(self.run_fixture().returncode, 0)
        report = json.loads(self.report.read_bytes())
        report["credits_used"] -= 1
        self.report.write_text(json.dumps(report), encoding="utf-8")
        self.assertEqual(self.command("preview-note", "--report", self.report).returncode, 1)

    def test_inconsistent_model_profile_is_rejected(self):
        self.assertEqual(self.run_fixture().returncode, 0)
        report = json.loads(self.report.read_bytes())
        report["attempts"][0]["model"] = report["attempts"][-1]["model"]
        self.report.write_text(json.dumps(report), encoding="utf-8")
        self.assertEqual(self.command("preview-note", "--report", self.report).returncode, 1)

    def test_fallback_report_can_be_exported(self):
        result = self.command(
            "run", "--config", "examples/policy.json", "--task", "examples/release-note.json",
            "--simulate-unavailable", "local-review", "--out", self.report,
        )
        self.assertEqual(result.returncode, 0)
        digest = hashlib.sha256(self.report.read_bytes()).hexdigest()
        self.assertEqual(self.export(digest).returncode, 0)

    def test_directory_cannot_be_used_as_json_input(self):
        self.assertEqual(self.run_fixture(self.temp).returncode, 1)
        self.assertFalse(self.report.exists())

    def test_existing_symlink_is_preserved(self):
        self.assertEqual(self.run_fixture().returncode, 0)
        digest = hashlib.sha256(self.report.read_bytes()).hexdigest()
        self.note.symlink_to(self.report.name)
        self.assertEqual(self.export(digest).returncode, 1)
        self.assertTrue(self.note.is_symlink())
        self.assertEqual(hashlib.sha256(self.report.read_bytes()).hexdigest(), digest)

    def test_existing_report_is_preserved(self):
        self.report.write_text("original", encoding="utf-8")
        self.assertEqual(self.run_fixture().returncode, 1)
        self.assertEqual(self.report.read_text(encoding="utf-8"), "original")

    def test_budget_cap_blocks_export_even_with_the_matching_digest(self):
        self.env["ORCHESTRATOR_MAX_CREDITS"] = "4"
        self.assertEqual(self.run_fixture().returncode, 2)
        raw = self.report.read_bytes()
        self.assertEqual(json.loads(raw)["credits_used"], 0)
        self.assertEqual(self.export(hashlib.sha256(raw).hexdigest()).returncode, 1)

    def test_duplicate_input_fields_are_rejected(self):
        task = self.temp / "duplicate.json"
        task.write_text('{"title":"A","title":"B"}', encoding="utf-8")
        self.assertEqual(self.run_fixture(task).returncode, 1)
        self.assertFalse(self.report.exists())

    def test_noninteractive_payload_renders_as_literal_text(self):
        task = self.temp / "literal.json"
        data = {
            "title": "[[Another note]]",
            "facts": ["<b>Example</b>", "![[Attachment]]"],
            "tier": "standard",
            "locale": "en",
        }
        task.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(self.run_fixture(task).returncode, 0)
        result = self.command("preview-note", "--report", self.report)
        self.assertEqual(result.returncode, 0)
        self.assertIn("\n    [[Another note]]\n    <b>Example</b>\n    ![[Attachment]]\n", result.stdout)
