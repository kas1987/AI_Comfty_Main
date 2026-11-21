from dataclasses import dataclass, field
from pathlib import Path
import json

from comfyui_harness.paths import REGISTRY_PATH

# Human-readable family labels -> internal registry keys
FAMILY_ALIASES = {
    "Pony_PMP6": "PMP",
    "SDXL_BSY": "BSY",
    "PMP": "PMP",
    "BSY": "BSY",
}

_LABEL_MAP = {"PMP": "Pony_PMP6", "BSY": "SDXL_BSY"}


@dataclass
class WorkflowRecipe:
    checkpoint: str  # e.g. "PMP6_PR23_merge35.safetensors"
    checkpoint_path: str  # e.g. ".01_Best\\PMP6_PR23_merge35.safetensors"
    checkpoint_family: str  # internal key: "PMP" or "BSY"
    family_label: str  # human-readable: "Pony_PMP6" or "SDXL_BSY"
    sampler: str
    scheduler: str
    steps: int
    cfg: float
    width: int
    height: int
    seed: int
    positive_prompt: str  # fully composed — use directly or append scene_tags
    negative_prompt: str  # fully composed
    loras: list = field(default_factory=list)  # [{name, strength_model, strength_clip}]


class HarnessRegistry:
    def __init__(self, path: Path = REGISTRY_PATH):
        self._path = path
        self._data: dict = {}
        self._loaded = False

    def load(self) -> None:
        with open(self._path, encoding="utf-8") as f:
            raw = json.load(f)
        self._data = raw["registry"]
        self._loaded = True

    def _ensure_loaded(self) -> None:
        if not self._loaded:
            self.load()

    def get_recipe(self, ethnicity: str, act: str, family: str = "Pony_PMP6") -> "WorkflowRecipe":
        self._ensure_loaded()
        family_key = FAMILY_ALIASES.get(family)
        if family_key is None:
            raise ValueError(f"Unknown family: {family!r}. Valid: {list(FAMILY_ALIASES)}")
        if ethnicity not in self._data:
            raise ValueError(f"Unknown ethnicity: {ethnicity!r}. Valid: {self.list_ethnicities()}")
        if act not in self._data[ethnicity]:
            raise ValueError(f"Unknown act: {act!r}. Valid: {self.list_acts()}")
        if family_key not in self._data[ethnicity][act]:
            raise ValueError(f"Family {family!r} not available for {ethnicity}/{act}")
        entry = self._data[ethnicity][act][family_key]
        return WorkflowRecipe(
            checkpoint=entry["checkpoint"],
            checkpoint_path=entry["checkpoint_path"],
            checkpoint_family=family_key,
            family_label=_LABEL_MAP[family_key],
            sampler=entry["sampler"],
            scheduler=entry["scheduler"],
            steps=entry["steps"],
            cfg=float(entry["cfg"]),
            width=entry["width"],
            height=entry["height"],
            seed=entry.get("seed", 4000),
            positive_prompt=entry["positive_prompt"],
            negative_prompt=entry.get("negative_prompt", ""),
            loras=entry.get("loras", []),
        )

    def list_ethnicities(self) -> list:
        self._ensure_loaded()
        return sorted(self._data.keys())

    def list_acts(self) -> list:
        self._ensure_loaded()
        if not self._data:
            return []
        first_eth = next(iter(self._data.values()))
        return sorted(first_eth.keys())

    def validate_pair(self, ethnicity: str, act: str) -> bool:
        self._ensure_loaded()
        return ethnicity in self._data and act in self._data.get(ethnicity, {})
