from __future__ import annotations

from dataclasses import dataclass, asdict


CEVITA_TERMS = {
    "cevita",
    "能力进化体",
    "能力进化",
    "神经元",
    "记忆",
    "本地学习",
    "自我进化",
    "四层闭环",
    "cevita",
}

VOICE_ALIASES = {
    "能力净化器": "能力进化体",
    "能力净化体": "能力进化体",
    "能力计划题": "能力进化体",
    "能力计划体": "能力进化体",
    "能力进化题": "能力进化体",
    "能力进化器": "能力进化体",
}


@dataclass
class NormalizationResult:
    original: str
    normalized: str
    changed: bool
    context_matched: bool
    replacements: list[dict[str, str]]
    rule: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def is_cevita_context(text: str) -> bool:
    lowered = text.lower()
    return any(term.lower() in lowered for term in CEVITA_TERMS)


def normalize_chairman_text(text: str, *, force_cevita_context: bool = False) -> NormalizationResult:
    """Normalize likely speech-to-text mistakes only when the context is about Cevita.

    The Chairman explicitly corrected this rule: these aliases are not globally
    rewritten, because sometimes the literal phrase may be intended. They are
    rewritten only when the surrounding text is clearly about Cevita / 能力进化体,
    or when the caller deliberately passes force_cevita_context=True.
    """

    context = force_cevita_context or is_cevita_context(text)
    normalized = text
    replacements: list[dict[str, str]] = []
    if context:
        for wrong, right in VOICE_ALIASES.items():
            if wrong in normalized:
                normalized = normalized.replace(wrong, right)
                replacements.append({"from": wrong, "to": right})
    return NormalizationResult(
        original=text,
        normalized=normalized,
        changed=normalized != text,
        context_matched=context,
        replacements=replacements,
        rule="Only map 能力净化器/能力计划题/能力进化题 style speech errors to 能力进化体 in Cevita-related context.",
    )

