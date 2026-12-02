
import sys
import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "backend")
)

import spark_graphiti_mcp as sidecar

class GroupsEdgesNotFoundError(Exception):
    pass

def timeline(nodes, edge_error, entity):
    graph = object.__new__(sidecar.TemporalGraph)
    graph._driver = object()

    graph._client = AsyncMock(return_value=SimpleNamespace(
        search_=AsyncMock(
            return_value=SimpleNamespace(nodes=nodes)
        )
    ))

    edges = AsyncMock(side_effect=edge_error)

    modules = {
        "graphiti_core.edges": SimpleNamespace(
            EntityEdge=SimpleNamespace(get_by_group_ids=edges)
        ),
        "graphiti_core.errors": SimpleNamespace(
            GroupsEdgesNotFoundError=GroupsEdgesNotFoundError
        ),
        "graphiti_core.search.search_config_recipes": SimpleNamespace(
            NODE_HYBRID_SEARCH_RRF=object()
        ),
        "graphiti_core.search.search_filters": SimpleNamespace(
            SearchFilters=lambda: object()
        )
    }

    with patch.dict(sys.modules, modules):
        with patch.object(
            sidecar, "_entity",
            side_effect=lambda n: {"name": n.name}
        ):
            return asyncio.run(graph.timeline("vyndi", entity))

def test_empty_graph_returns_no_facts():
    result = timeline([], GroupsEdgesNotFoundError(), "ZEPHYR-731")
    assert result["facts"] == []
    assert result["entities"] == []

def test_spoken_entity_identifier_matches():
    nodes = [
        SimpleNamespace(name="ZEPHYR-731", uuid="fixture-one")
    ]

    result = timeline(
        nodes, GroupsEdgesNotFoundError(), "Zephyr 731"
    )

    assert result["entities"] == [{"name": "ZEPHYR-731"}]
    assert result["facts"] == []

def test_unrelated_entity_not_used_as_fallback():
    nodes = [
        SimpleNamespace(name="OTHER-999", uuid="fixture-two")
    ]

    result = timeline(nodes, None, "ZEPHYR-731")
    assert result["entities"] == []

def test_genuine_driver_failure_not_hidden():
    nodes = [
        SimpleNamespace(name="ZEPHYR-731", uuid="fixture-one")
    ]

    with pytest.raises(sidecar.GraphitiUnavailable):
        timeline(nodes, RuntimeError("fixture failure"), "ZEPHYR-731")

def test_existing_index_not_recreated():
    graph = object.__new__(sidecar.TemporalGraph)
    statement = "CALL CREATE_FTS_INDEX('Entity', 'test_index', ['name']);"

    driver = SimpleNamespace(execute_query=AsyncMock(
        return_value=([
            {"table name": "Entity", "index name": "test_index"}
        ], None, None)
    ))

    asyncio.run(graph._ensure_indices(driver, [statement]))

    assert driver.execute_query.await_count == 1
    assert "SHOW_INDEXES" in driver.execute_query.await_args.args[0]

def test_index_failure_not_silently_ignored():
    graph = object.__new__(sidecar.TemporalGraph)

    driver = SimpleNamespace(execute_query=AsyncMock(
        side_effect=RuntimeError("fixture failure")
    ))

    with pytest.raises(sidecar.GraphitiUnavailable):
        asyncio.run(graph._ensure_indices(
            driver,
            ["CALL CREATE_FTS_INDEX('Entity', 'test_index', ['name']);"]
        ))
