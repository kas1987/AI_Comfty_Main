"""Named prompt parts that render to positive/negative strings."""
from __future__ import annotations

from dataclasses import dataclass, field


_DEFAULT_PART_ORDER = ("quality", "subject", "act", "camera")


def split_chunks(text: str) -> list[str]:
    """Comma-separated prompt chunks (strip empties)."""
    return [c.strip() for c in (text or "").split(",") if c.strip()]


def _norm_chunk(chunk: str) -> str:
    return " ".join(chunk.strip().lower().split())


def find_repeated_chunks(*parts: str) -> list[tuple[str, int]]:
    """Return (chunk, count) for chunks that appear more than once across parts.

    Matching is case/whitespace-insensitive; the first-seen spelling is kept.
    """
    counts: dict[str, int] = {}
    display: dict[str, str] = {}
    for part in parts:
        for chunk in split_chunks(part):
            key = _norm_chunk(chunk)
            if not key:
                continue
            counts[key] = counts.get(key, 0) + 1
            display.setdefault(key, chunk)
    return [(display[k], n) for k, n in counts.items() if n > 1]


def dedupe_chunks_in_order(*parts: str) -> list[str]:
    """Join parts then keep first occurrence of each normalized chunk."""
    seen: set[str] = set()
    out: list[str] = []
    for part in parts:
        for chunk in split_chunks(part):
            key = _norm_chunk(chunk)
            if key in seen:
                continue
            seen.add(key)
            out.append(chunk)
    return out


@dataclass
class PromptRecipe:
    """Prompt parts for a Generation Run. Taxonomy resolution is a later adapter."""

    quality: str = ""
    subject: str = ""
    act: str = ""
    camera: str = ""
    negatives: list[str] = field(default_factory=list)
    extras: dict[str, str] = field(default_factory=dict)
    # Default matches ported sweeps. Override (e.g. camera before act) when light/angle must win CLIP attention.
    part_order: tuple[str, ...] = _DEFAULT_PART_ORDER
    # When True, drop later duplicate chunks (e.g. 1girl in subject and act).
    dedupe_chunks: bool = False

    def ordered_part_texts(self) -> list[str]:
        order = self.part_order or _DEFAULT_PART_ORDER
        return [p for name in order if (p := getattr(self, name, ""))]

    def repeat_report(self) -> list[tuple[str, int]]:
        return find_repeated_chunks(*self.ordered_part_texts())

    def render(self) -> tuple[str, str]:
        """Join parts the same way the ported sweeps do: comma-space between non-empty parts."""
        parts = self.ordered_part_texts()
        if self.dedupe_chunks:
            positive = ", ".join(dedupe_chunks_in_order(*parts))
        else:
            positive = ", ".join(parts)
        negative = ", ".join(n for n in self.negatives if n)
        return positive, negative

    def parts_dict(self) -> dict:
        """Structured parts for run metadata (no re-parse of rendered text)."""
        return {
            "quality": self.quality,
            "subject": self.subject,
            "act": self.act,
            "camera": self.camera,
            "negatives": list(self.negatives),
            "extras": dict(self.extras),
            "part_order": list(self.part_order or _DEFAULT_PART_ORDER),
            "dedupe_chunks": self.dedupe_chunks,
        }


def family_recipe(challenge: dict, family: str, style: str) -> PromptRecipe:
    """Art family adapter; preserve each established suite's exact rendered text."""
    if style == 'realism':
        if family not in ('sdxl', 'lightning', 'illustrious', 'bsy', 'digital'):
            raise ValueError(f'Unknown Realism family: {family}')
        text = challenge['positive']
        if family == 'illustrious':
            text = 'masterpiece, best quality, ' + text.replace('Stable_Yogis_PDXL_Positives, ', '')
        elif family == 'bsy' and not text.startswith('Stable_Yogis'):
            text = 'Stable_Yogis_PDXL_Positives, ' + text
    elif style == 'semi':
        if family not in ('pony', 'illustrious'):
            raise ValueError(f'Unknown Semi family: {family}')
        text = challenge['positive_illustrious' if family == 'illustrious' else 'positive_pony']
    elif style == 'game':
        if family not in ('cg3d', 'unreal'):
            raise ValueError(f'Unknown Game family: {family}')
        text = challenge['positive_cg3d' if family == 'cg3d' else 'positive_unreal']
    else:
        raise ValueError(f'Unknown recipe style: {style}')
    return PromptRecipe(subject=text, extras={'family': family, 'style': style})


def vary(recipe: PromptRecipe, axis: str, value: str) -> PromptRecipe:
    """Change exactly one named part without modifying the original recipe."""
    from dataclasses import replace
    if axis == 'negative':
        return replace(recipe, negatives=[value])
    if axis not in ('quality', 'subject', 'act', 'camera'):
        raise ValueError(f'Unknown wording axis: {axis}')
    return replace(recipe, **{axis: value})
