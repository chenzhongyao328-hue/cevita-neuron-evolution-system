from __future__ import annotations

from .store import MemoryRecord, CevitaStore


def learn_correction(
    store: CevitaStore,
    project: str,
    problem: str,
    chairman_correction: str,
    new_rule: str,
    source: str = "chairman-correction",
) -> dict[str, str]:
    correction_text = (
        f"Problem: {problem}\n"
        f"Chairman correction: {chairman_correction}\n"
        f"Rule to apply next time: {new_rule}"
    )
    correction_id = store.add_memory(
        MemoryRecord(
            type="correction",
            project=project,
            text=correction_text,
            source=source,
            confidence=0.95,
            metadata={
                "problem": problem,
                "chairman_correction": chairman_correction,
                "new_rule": new_rule,
            },
        )
    )
    lesson_id = store.add_memory(
        MemoryRecord(
            type="lesson",
            project=project,
            text=new_rule,
            source=f"derived-from:{correction_id}",
            confidence=0.9,
            metadata={"correction_id": correction_id, "problem": problem},
        )
    )
    edge_id = store.add_edge(correction_id, lesson_id, "promotes_to_rule", source=source, confidence=0.9)
    audit_id = store.write_audit(
        event="learning.correction",
        action="memory.add",
        target=project,
        risk_level="L1",
        result="ok",
        reason="chairman correction converted to correction + lesson memory",
        evidence=[correction_id, lesson_id, edge_id],
    )
    return {"correction_id": correction_id, "lesson_id": lesson_id, "edge_id": edge_id, "audit_id": audit_id}

