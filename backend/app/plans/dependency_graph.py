"""Deterministic validation and traversal of directed task dependencies."""

from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass
from heapq import heapify, heappop, heappush
from uuid import UUID


class InvalidDependencyGraph(ValueError):
    """The supplied edges do not describe a valid task graph."""


def _outgoing(edges: Iterable[tuple[UUID, UUID]]) -> dict[UUID, list[UUID]]:
    adjacency: dict[UUID, list[UUID]] = defaultdict(list)
    for source, target in edges:
        adjacency[source].append(target)
    return adjacency


def would_create_cycle(
    edges: Iterable[tuple[UUID, UUID]], prerequisite: UUID, dependent: UUID
) -> bool:
    """Check whether an edge would close a path from the dependent to its prerequisite."""
    outgoing = _outgoing(edges)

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


@dataclass(frozen=True)
class DownstreamPaths:
    """Shortest distances in discovery order and their shared predecessor tree."""

    distances: dict[UUID, int]
    _predecessors: dict[UUID, UUID]

    def path_to(self, task_id: UUID) -> list[UUID]:
        """Reconstruct a reachable task's path, including both endpoints."""
        distance = self.distances[task_id]
        path = [task_id]
        for _ in range(distance):
            path.append(self._predecessors[path[-1]])
        path.reverse()
        return path


class DependencyGraph:
    """An in-memory adjacency list for one active project snapshot."""

    def __init__(self, task_ids: Iterable[UUID], edges: Iterable[tuple[UUID, UUID]]) -> None:
        self._tasks = set(task_ids)
        self._outgoing = _outgoing(edges)
        for source, targets in self._outgoing.items():
            if source not in self._tasks or not self._tasks.issuperset(targets):
                raise InvalidDependencyGraph("Dependency endpoints must belong to the graph")
            targets.sort()

    def downstream(self, start: UUID) -> DownstreamPaths:
        """Find reachable tasks by breadth-first search with stable UUID tie-breaking."""
        return self.downstream_from([start])

    def downstream_from(self, starts: Iterable[UUID]) -> DownstreamPaths:
        """Visit shared descendants once, retaining a shortest path from any root."""
        roots = sorted(set(starts))
        if not self._tasks.issuperset(roots):
            raise ValueError("Starting task must belong to the graph")
        distances = dict.fromkeys(roots, 0)
        predecessors: dict[UUID, UUID] = {}
        pending = deque(roots)
        while pending:
            task_id = pending.popleft()
            for dependent in self._outgoing.get(task_id, ()):
                if dependent not in distances:
                    distances[dependent] = distances[task_id] + 1
                    predecessors[dependent] = task_id
                    pending.append(dependent)

        for root in roots:
            del distances[root]
        return DownstreamPaths(distances, predecessors)

    def topological_order(self) -> list[UUID]:
        """Order prerequisites first, taking the smallest eligible UUID at each step."""
        incoming = dict.fromkeys(self._tasks, 0)
        for targets in self._outgoing.values():
            for target in targets:
                incoming[target] += 1

        available = [task_id for task_id, count in incoming.items() if count == 0]
        heapify(available)
        order: list[UUID] = []
        while available:
            task_id = heappop(available)
            order.append(task_id)
            for dependent in self._outgoing.get(task_id, ()):
                incoming[dependent] -= 1
                if incoming[dependent] == 0:
                    heappush(available, dependent)

        if len(order) != len(self._tasks):
            raise InvalidDependencyGraph("Dependency graph contains a cycle")
        return order
