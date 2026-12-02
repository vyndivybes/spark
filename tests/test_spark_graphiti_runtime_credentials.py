
import asyncio
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch, AsyncMock

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "backend")
)

from spark_integrations import Integrations

class GraphitiCredentialsTest(unittest.TestCase):

    def test_graphiti_receives_scoped_credentials(self):
        config = {
            "graphiti": {
                "command": "fixture",
                "read_tools": ["graph_status"],
                "env": {"EXISTING": "preserved"}
            },
            "other": {
                "command": "fixture",
                "read_tools": ["status"]
            }
        }

        secrets = {
            "SPARK_GRAPHITI_GROQ_API_KEY": "fixture-groq",
            "SPARK_GRAPHITI_GEMINI_API_KEY": "fixture-gemini"
        }

        with patch.dict(os.environ, secrets):
            with patch("spark_integrations.ReaClient") as client:
                client.return_value.request = AsyncMock(
                    return_value=[]
                )

                services = Integrations(config=config)

                async def run():
                    await services.execute(
                        "graphiti", "mcp_discover", {}
                    )
                    await services.execute(
                        "other", "mcp_discover", {}
                    )

                asyncio.run(run())

                self.assertEqual(
                    client.call_args_list[0].args[2],
                    {
                        "EXISTING": "preserved",
                        "GROQ_API_KEY": "fixture-groq",
                        "GEMINI_API_KEY": "fixture-gemini"
                    }
                )

                self.assertIsNone(
                    client.call_args_list[1].args[2]
                )

if __name__ == "__main__":
    unittest.main()
