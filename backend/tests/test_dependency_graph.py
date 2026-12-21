"""Exercise deterministic cycle validation without database or network access."""

from uuid import UUID

from app.plans.dependency_graph import would_create_cycle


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
