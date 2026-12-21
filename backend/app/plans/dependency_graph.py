"""Deterministic validation of directed task dependencies."""

from collections import defaultdict
from collections.abc import Iterable
from uuid import UUID


def would_create_cycle(
    edges: Iterable[tuple[UUID, UUID]], prerequisite: UUID, dependent: UUID
) -> bool:
    """Check whether an edge would close a path from the dependent to its prerequisite."""
    outgoing: dict[UUID, list[UUID]] = defaultdict(list)
    for source, target in edges:
        outgoing[source].append(target)

    pending = [dependent]
    visited = {dependent}
    while pending:
        node = pending.pop()
        if node == prerequisite:
            return True
        for neighbor in outgoing.get(node, ()):
            if neighbor not in visited:
                visited.add(neighbor)
                pending.append(neighbor)
    return False
