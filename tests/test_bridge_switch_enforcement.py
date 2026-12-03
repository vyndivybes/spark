"""Regression tests for bridge kill-switch enforcement and mission preset validity."""

from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path

from spark_bridge_switches import BridgeSwitchStore, DEFAULT_BRIDGES
from spark_intelligence.runtime import PolicyError, Runtime
from spark_productivity import WorkbenchError
from spark_workbench import Workbench
from spark_workspace import SparkWorkspace


class BridgeSwitchEnforcementTests(unittest.TestCase):
    def test_all_17_switches_resolve_and_enforce(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = BridgeSwitchStore(Path(tmp) / "bridge-switches.json")
            self.assertEqual(len(store.status()["bridges"]), 17)
            for bridge_id in DEFAULT_BRIDGES:
                self.assertTrue(store.is_enabled(bridge_id))
                store.set_enabled(bridge_id, False)
                self.assertFalse(store.is_enabled(bridge_id))
                with self.assertRaises(WorkbenchError):
                    store.require_enabled(bridge_id, WorkbenchError)
                store.set_enabled(bridge_id, True)
                self.assertTrue(store.is_enabled(bridge_id))

    def test_workbench_integrations_sync_and_autonomy_honor_kill_switches(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = SparkWorkspace(Path(tmp))
            wb = Workbench(ws)
            try:
                # 1. Obsidian kill switch blocks vault queries and marks sync source disabled
                wb.bridge_switches.set_enabled("obsidian", False)
                with self.assertRaisesRegex(WorkbenchError, "Obsidian is disabled by its bridge kill switch"):
                    asyncio.run(wb.execute("knowledge_notes", "default", {"query": "test"}))
                sync_state = wb.sync.status()
                obs_rows = [r for r in sync_state["sources"] if r["service"] == "obsidian"]
                self.assertTrue(obs_rows and obs_rows[0]["state"] == "disabled")
                with self.assertRaisesRegex(WorkbenchError, "Obsidian is disabled by its bridge kill switch"):
                    wb.sync.cached("obsidian/vault_notes")

                # 2. Messaging kill switches block WhatsApp, Telegram, and Signal hub actions
                for ch in ("whatsapp", "telegram", "signal"):
                    wb.bridge_switches.set_enabled(ch, False)
                    with self.assertRaisesRegex(WorkbenchError, "disabled by its bridge kill switch"):
                        asyncio.run(wb.execute("hub_receive", "default", {"channel": ch}))
                # Disconnect and status remain available for safe teardown/inspection
                self.assertIn("providers", asyncio.run(wb.execute("hub_status", "default", {})))

                # 3. MCP / Enterprise bridges block execute when disabled
                for server, switch_id in (
                    ("gmail", "gmail"),
                    ("google-drive", "gdrive"),
                    ("graphiti", "graphiti"),
                    ("graphify", "graphify"),
                    ("vaos-jarvis", "vaos"),
                    ("vyndi-os", "vyndi_os"),
                    ("vedm", "vedm"),
                ):
                    wb.bridge_switches.set_enabled(switch_id, False)
                    with self.assertRaisesRegex(WorkbenchError, "disabled by its bridge kill switch"):
                        asyncio.run(wb.integrations.execute(server, "mcp_discover", {}))

                # 4. LangGraph & LLM-Wiki switches block execution
                wb.bridge_switches.set_enabled("langgraph", False)
                with self.assertRaisesRegex(WorkbenchError, "LangGraph is disabled by its bridge kill switch"):
                    asyncio.run(wb.execute("agents_codeact", "default", {"code": "1 + 1"}))

                wb.bridge_switches.set_enabled("llm_wiki", False)
                with self.assertRaisesRegex(WorkbenchError, "LLM-Wiki is disabled by its bridge kill switch"):
                    asyncio.run(wb.execute("project_memory_list", "default", {"kind": None, "query": None}))

                # 5. Autonomy kill switch blocks running or enabling scheduler while keeping cancel/snapshot open
                job = asyncio.run(
                    wb.execute(
                        "agent_create",
                        "default",
                        {
                            "title": "Search project knowledge",
                            "plan": [{"action": "search_documents", "args": {"query": "summary"}, "depends": []}],
                        },
                    )
                )
                self.assertEqual(job["state"], "awaiting_approval")
                asyncio.run(
                    wb.execute(
                        "agent_authorize",
                        "default",
                        {"id": job["id"], "plan_hash": job["plan_hash"], "approved": True},
                    )
                )
                wb.bridge_switches.set_enabled("autonomy", False)
                with self.assertRaisesRegex(WorkbenchError, "Autonomy is disabled by its bridge kill switch"):
                    asyncio.run(wb.execute("agent_run", "default", {"id": job["id"]}))
                with self.assertRaisesRegex(WorkbenchError, "Autonomy is disabled by its bridge kill switch"):
                    asyncio.run(wb.execute("agent_scheduler", "default", {"enabled": True, "approved": True}))
                # Disabling scheduler and cancelling jobs must remain allowed while autonomy is OFF
                cancelled = asyncio.run(wb.execute("agent_cancel", "default", {"id": job["id"]}))
                self.assertEqual(cancelled["state"], "cancelled")
            finally:
                asyncio.run(wb.intelligence.close())
                asyncio.run(wb.sync.close())
                asyncio.run(wb.integrations.close())

    def test_search_knowledge_mission_preset_is_accepted_by_runtime(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rt = Runtime(Path(tmp), executor=lambda *_: None)
            try:
                job = rt.create(
                    "default",
                    "Search project knowledge",
                    [{"action": "search_documents", "args": {"query": "summary"}, "depends": []}],
                )
                self.assertEqual(job["state"], "awaiting_approval")
                with self.assertRaises(PolicyError):
                    rt.create(
                        "default",
                        "Invalid legacy preset",
                        [{"action": "memory_search", "args": {"query": "summary"}, "depends": []}],
                    )
            finally:
                asyncio.run(rt.close())


if __name__ == "__main__":
    unittest.main()
