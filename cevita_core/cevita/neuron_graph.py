from __future__ import annotations

from dataclasses import dataclass

from .store import MemoryRecord, CevitaStore


@dataclass(frozen=True)
class NeuronNode:
    kind: str
    label: str
    project: str = "global"
    source: str = "manual"
    confidence: float = 0.8


class NeuronGraph:
    """A lightweight graph for the cevita memory tree.

    This is not an internet network. It is a local neuron graph: user habits,
    projects, files, lessons, rules, scripts, quality gates and permissions are
    nodes; relations such as belongs_to, corrects, promotes_to_rule and depends_on
    are edges.
    """

    def __init__(self, store: CevitaStore):
        self.store = store

    def add_node(self, node: NeuronNode) -> str:
        return self.store.add_memory(
            MemoryRecord(
                type=node.kind,
                project=node.project,
                text=node.label,
                source=node.source,
                confidence=node.confidence,
            )
        )

    def connect(
        self,
        from_id: str,
        to_id: str,
        relation: str,
        source: str = "manual",
        confidence: float = 0.8,
    ) -> str:
        return self.store.add_edge(from_id, to_id, relation, source=source, confidence=confidence)

