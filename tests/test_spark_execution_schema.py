
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

EXPECTED = {
    "skills", "memories", "status",
    "execution_status", "execution_local", "execution_denied"
}

def entries(node):
    if not isinstance(node, ast.Dict):
        return {}
    return {
        k.value: v for k, v in zip(node.keys, node.values)
        if isinstance(k, ast.Constant) and isinstance(k.value, str)
    }

def locate(source):
    tree = ast.parse(source)
    tools = []

    for node in ast.walk(tree):
        fields = entries(node)
        name = fields.get("name")

        if isinstance(name, ast.Constant):
            if name.value == "ask_hermes_experience":
                tools.append(node)

    if len(tools) != 1:
        raise RuntimeError("Tool declaration missing or ambiguous")

    tool = tools[0]
    enums = []

    for node in ast.walk(tool):
        value = entries(node).get("enum")

        if isinstance(value, (ast.List, ast.Tuple)):
            choices = ast.literal_eval(value)

            if {"skills", "memories", "status"} <= set(choices):
                enums.append(value)

    if len(enums) != 1:
        print(ast.get_source_segment(source, tool))
        raise RuntimeError("Provider enum missing or ambiguous")

    return tool, enums[0]

class CinematicSchemaTests(unittest.TestCase):
    def test_execution_schema(self):
        source = (
            ROOT / "backend/spark_cinematic_tools.py"
        ).read_text(encoding="utf-8-sig")

        _, enum = locate(source)

        self.assertEqual(
            set(ast.literal_eval(enum)),
            EXPECTED,
            "CINEMATIC_ENUM_MISSING"
        )

if __name__ == "__main__":
    unittest.main()
