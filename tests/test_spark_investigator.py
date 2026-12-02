"""End-to-end and unit tests for SPARK's investigation, browser scrolling,
persistent project memory, self-learning playbooks, cognitive workflow,
multimodal/spatial landmarks, read-only REA diagnostics, and approved file drafting.
"""
import asyncio
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from spark_browser_session import BrowserSessions
from spark_investigator import (
    ApprovedFileDrafter,
    CognitiveTaskTracker,
    InvestigatorError,
    ProjectMemoryStore,
    build_investigation_report,
    check_rea_availability,
    inspect_local_artifact,
)
from spark_workspace import SparkWorkspace
from spark_workbench import Workbench


class BrowserScrollingAndLandmarksTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        class Socket:
            async def emit(self, event, data, room=None):
                pass
        self.page = AsyncMock()
        self.sessions = BrowserSessions(Socket(), lambda sid: True)

    async def test_scroll_to_heading_and_nested_container_and_load_more(self):
        self.page.evaluate.side_effect = [
            {"found": False, "moved": True, "reason": "scrolling", "scrollPercent": 45, "scrollHeightBefore": 1000, "scrollHeightAfter": 1400},
            {"found": True, "moved": True, "reason": "target_found", "targetText": "Root Cause Analysis", "tag": "h2", "bounds": {"x": 20, "y": 120, "width": 300, "height": 32}, "scrollPercent": 78, "scrollHeight": 1400},
        ]
        result = await self.sessions._apply(self.page, {
            "action": "scroll",
            "direction": "to_heading",
            "target": "Root Cause Analysis",
            "container": "#report-pane",
            "load_more": True,
            "max_steps": 3,
        })
        self.assertTrue(result["found"])
        self.assertEqual(result["reason"], "target_found")
        self.assertEqual(result["steps"], 2)
        self.assertEqual(result["targetText"], "Root Cause Analysis")

    async def test_revalidate_landmark_detects_layout_shift(self):
        self.page.evaluate.return_value = {
            "valid": False,
            "reason": "layout_shifted",
            "shifted": True,
            "matchedText": "Save Report",
            "currentBounds": {"x": 400, "y": 500, "width": 120, "height": 36},
            "currentUrl": "http://127.0.0.1:8080/fixture.html",
        }
        res = await self.sessions._apply(self.page, {
            "action": "revalidate_landmark",
            "selector": "#save-btn",
            "text": "Save Report",
            "url": "http://127.0.0.1:8080/fixture.html",
            "bounds": {"x": 100, "y": 200, "width": 120, "height": 36},
        })
        self.assertFalse(res["valid"])
        self.assertTrue(res["shifted"])
        self.assertEqual(res["reason"], "layout_shifted")


class EndToEndInvestigationPathTests(unittest.TestCase):
    def test_full_working_path_and_restart_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "spark-data"
            project_dir = Path(tmp) / "approved-project"
            project_dir.mkdir(parents=True, exist_ok=True)

            # Local test fixture artifact with an observable runtime error
            log_fixture = project_dir / "runtime.log"
            log_fixture.write_text(
                "2026-11-29 01:00:00 INFO Startup complete\n"
                "2026-11-29 01:00:05 ERROR TimeoutError: downstream socket stalled\n",
                encoding="utf-8",
            )

            # 1. Read-only REA check & local artifact inspection
            rea_status = check_rea_availability()
            self.assertIn("rea_available", rea_status)
            diag = inspect_local_artifact(log_fixture, project_dir)
            self.assertTrue(diag["read_only"])
            self.assertEqual(len(diag["findings"]), 1)
            self.assertIn("TimeoutError", diag["findings"][0]["evidence"])

            # 2. Cognitive workflow + multimodal & spatial context
            tracker = CognitiveTaskTracker(data_dir)
            task = tracker.start_task("spark-demo", goal="Investigate socket stall on test page")
            tid = task["task_id"]
            tracker.add_evidence("spark-demo", tid, kind="log", summary=diag["findings"][0]["evidence"], source=str(log_fixture))
            tracker.add_context_item("spark-demo", tid, modality="screenshot", label="Scrolled to target heading", summary="Captured heading #diagnostics", ref="fixture://diagnostics")
            tracker.save_landmark("spark-demo", tid, label="Diagnostics heading", selector="#diagnostics", url="http://127.0.0.1/test.html", text="Diagnostics", role="heading", bounds={"x": 40, "y": 100, "width": 200, "height": 32})
            tracker.track_assumption("spark-demo", tid, text="Local backend is listening", status="confirmed")
            tracker.add_hypothesis("spark-demo", tid, cause="Socket timeout due to blocked event loop", confidence=0.85, supporting=[diag["findings"][0]["evidence"]])
            tracker.revise_plan("spark-demo", tid, reason="Found TimeoutError in runtime.log", selected_check="Inspect socket timeout handler", next_action="Draft investigation report", status="ready")

            # Simulate restart by creating a new CognitiveTaskTracker
            resumed = CognitiveTaskTracker(data_dir).load_task("spark-demo", tid)
            summary = CognitiveTaskTracker(data_dir).summarize(resumed)
            self.assertEqual(summary["status"], "ready")
            self.assertEqual(summary["evidence_count"], 1)
            self.assertEqual(summary["landmark_count"], 1)
            self.assertEqual(summary["revision_count"], 1)

            # 3. Draft Markdown report and save to approved project folder (preserving existing files)
            report = build_investigation_report(
                problem="Downstream socket stalled during page inspection",
                reproduction_status="Reproduced locally via runtime.log fixture",
                observed_evidence=resumed["evidence"],
                hypotheses=resumed["hypotheses"],
                proposed_fix="Ensure socket read loop uses bounded timeout and retry backoff.",
                verification_steps=["Run npm test", "Run pytest tests/test_spark_investigator.py"],
                sources=[str(log_fixture)],
            )
            self.assertIn("## Observed Findings (Evidence)", report["markdown"])
            self.assertIn("## Likely Causes (Hypotheses)", report["markdown"])

            drafter = ApprovedFileDrafter([project_dir])
            report_path = project_dir / "investigation-report.md"
            draft1 = drafter.create_draft(report_path, report["markdown"], preserve_existing=True)
            self.assertIn("preview", draft1)
            saved1 = drafter.approve_and_save(draft1["draft_id"], approved=True)
            self.assertTrue(saved1["saved"])
            self.assertEqual(Path(saved1["final_path"]), report_path.resolve())
            self.assertTrue(report_path.is_file())

            # Second draft preserves the existing file
            draft2 = drafter.create_draft(report_path, report["markdown"] + "\nUpdated note.\n", preserve_existing=True)
            self.assertTrue(draft2["existed"])
            saved2 = drafter.approve_and_save(draft2["draft_id"], approved=True)
            self.assertTrue(saved2["saved"])
            self.assertNotEqual(Path(saved2["final_path"]), report_path.resolve())
            self.assertEqual(Path(saved2["preserved_existing_path"]), report_path.resolve())

            # Path outside approved folder is rejected
            with self.assertRaises(InvestigatorError):
                drafter.create_draft(Path(tmp) / "outside.md", "nope")

            # 4. Persistent project memory + secret guard + playbooks + restart retrieval
            mem = ProjectMemoryStore(data_dir, playbook_threshold=2)
            with self.assertRaises(InvestigatorError):
                mem.remember("spark-demo", kind="preference", title="Bad secret", content="api_key=sk-1234567890abcdef", source="test")

            entry = mem.remember(
                "spark-demo",
                kind="verified_fix",
                title="Socket stall investigation report",
                content=f"Saved report at {saved1['final_path']}",
                source=str(log_fixture),
                tags=["socket", "investigation"],
            )
            mem.record_workflow_run("spark-demo", workflow_key="local-investigate", title="Local page investigation", steps=["Scroll to heading", "Inspect log", "Draft report"], succeeded=True)
            second = mem.record_workflow_run("spark-demo", workflow_key="local-investigate", title="Local page investigation", steps=["Scroll to heading", "Inspect log", "Draft report"], succeeded=True)
            self.assertIsNotNone(second["proposed_playbook"])
            pb_id = second["proposed_playbook"]["id"]
            adopted = mem.review_playbook("spark-demo", pb_id, adopt=True)
            self.assertEqual(adopted["status"], "adopted")

            # Simulate SPARK restart: new ProjectMemoryStore reads persisted memory
            restarted_mem = ProjectMemoryStore(data_dir)
            entries = restarted_mem.list_entries("spark-demo", query="Socket stall")
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0]["id"], entry["id"])
            md_export = restarted_mem.export_entries("spark-demo", fmt="markdown")
            self.assertIn("Socket stall investigation report", md_export)

            # Update and delete
            updated = restarted_mem.update_entry("spark-demo", entry["id"], content="Verified fix applied.")
            self.assertEqual(updated["content"], "Verified fix applied.")
            deleted = restarted_mem.delete_entry("spark-demo", entry["id"])
            self.assertTrue(deleted["deleted"])

    def test_workbench_integration(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = SparkWorkspace(tmp)
            wb = Workbench(ws)
            rea = wb._execute("rea_check_availability", "demo", {})
            self.assertIn("rea_available", rea)
            saved = wb._execute("project_memory_remember", "demo", {
                "kind": "decision",
                "title": "Use local diagnostics",
                "content": "Prefer read-only local diagnostics when REA MCP is unavailable.",
                "source": "unit-test",
                "verified_by": "tester",
                "tags": ["rea"],
                "metadata": {},
            })
            listed = wb._execute("project_memory_list", "demo", {"kind": "decision", "query": "local"})
            self.assertEqual(len(listed), 1)
            self.assertEqual(listed[0]["id"], saved["id"])


if __name__ == "__main__":
    unittest.main()
