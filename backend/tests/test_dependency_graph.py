"""Exercise deterministic graph algorithms without database or network access."""

from uuid import UUID

import pytest

from app.plans.dependency_graph import DependencyGraph, InvalidDependencyGraph, would_create_cycle


def test_cycle_detection_handles_diamonds_and_disconnected_nodes() -> None:
    a, b, c, d, e, f = (UUID(int=index) for index in range(1, 7))
    diamond = [(a, b), (a, c), (b, d), (c, d)]
    assert would_create_cycle(diamond, b, a)
    assert would_create_cycle(diamond, d, a)
    assert not would_create_cycle(diamond, b, c)
    assert not would_create_cycle([*diamond, (e, f)], f, a)


def test_cycle_detection_uses_an_iterative_search_for_long_chains() -> None:
    nodes = [UUID(int=index) for index in range(1, 5001)]
    chain = list(zip(nodes, nodes[1:], strict=False))
    assert would_create_cycle(chain, nodes[-1], nodes[0])
    assert not would_create_cycle(chain, nodes[0], nodes[-1])


def test_bfs_deduplicates_diamond_and_ignores_other_components_and_incoming_edges() -> None:
    a, b, c, d, independent, other_upstream = (UUID(int=index) for index in range(1, 7))
    edges = [(a, c), (c, d), (other_upstream, d), (b, d), (a, b)]
    for graph_edges in (edges, list(reversed(edges))):
        graph = DependencyGraph([d, c, b, a, independent, other_upstream], graph_edges)
        downstream = graph.downstream(a)
        assert list(downstream.distances.items()) == [(b, 1), (c, 1), (d, 2)]
        assert downstream.path_to(d) == [a, b, d]
        assert downstream.path_to(c) == [a, c]
        assert graph.downstream(independent).distances == {}


def test_bfs_uses_shortest_path_even_when_longer_branch_has_lower_ids() -> None:
    a, b, c, d, e = (UUID(int=index) for index in range(1, 6))
    graph = DependencyGraph([a, b, c, d, e], [(a, b), (b, c), (c, d), (a, e), (e, d)])
    downstream = graph.downstream(a)
    assert downstream.distances[d] == 2
    assert downstream.path_to(d) == [a, e, d]
    with pytest.raises(ValueError, match="Starting task"):
        graph.downstream(UUID(int=99))


def test_bfs_and_path_reconstruction_handle_long_linear_chains_iteratively() -> None:
    tasks = [UUID(int=index) for index in range(1, 5001)]
    graph = DependencyGraph(tasks, zip(tasks, tasks[1:], strict=False))
    downstream = graph.downstream(tasks[0])
    assert list(downstream.distances) == tasks[1:]
    assert downstream.distances[tasks[-1]] == 4999
    assert downstream.path_to(tasks[-1]) == tasks


def test_kahn_orders_all_components_and_breaks_ties_among_newly_eligible_nodes() -> None:
    a, b, c, d, isolated = (UUID(int=index) for index in range(1, 6))
    graph = DependencyGraph([isolated, d, c, b, a], [(d, a), (b, c)])
    assert graph.topological_order() == [b, c, d, a, isolated]
    assert DependencyGraph([], []).topological_order() == []


def test_topological_order_rejects_any_cycle_and_unknown_edge_endpoints() -> None:
    a, b, c, d = (UUID(int=index) for index in range(1, 5))
    graph = DependencyGraph([a, b, c, d], [(a, b), (c, d), (d, c)])
    with pytest.raises(InvalidDependencyGraph, match="cycle"):
        graph.topological_order()
    with pytest.raises(InvalidDependencyGraph, match="endpoints"):
        DependencyGraph([a], [(a, d)])
