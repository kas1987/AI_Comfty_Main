"""Seeds carry a role: screening, grid, or golden."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

SeedRole = Literal["baseline", "screening", "confirmation", "candidate_golden", "grid", "golden"]


@dataclass(frozen=True)
class Seed:
    """An integer seed plus its role. Only mastery may promote a seed to golden."""

    value: int
    role: SeedRole

    def __post_init__(self):
        if not isinstance(self.value, int) or isinstance(self.value, bool) or not 0 <= self.value < 2**64:
            raise ValueError('Seed must be an unsigned 64-bit integer')
        if self.role not in ('baseline', 'screening', 'confirmation', 'candidate_golden', 'grid', 'golden'):
            raise ValueError(f'Unknown seed role: {self.role}')


def baseline() -> Seed:
    return Seed(42042, 'baseline')


@dataclass(frozen=True)
class SeedSet:
    name: str
    version: str
    screening: tuple[int, ...]
    confirmation: tuple[int, ...]

    def __post_init__(self):
        for values in (self.screening, self.confirmation):
            if not values or len(set(values)) != len(values):
                raise ValueError('Seed sets must be nonempty and contain distinct values')
            for value in values:
                Seed(value, 'screening')
        if set(self.screening) & set(self.confirmation):
            raise ValueError('Screening and confirmation seeds must be disjoint')

    def seeds(self, role: str) -> list[Seed]:
        if role not in ('screening', 'confirmation'):
            raise ValueError('Select screening or confirmation')
        return [Seed(value, role) for value in getattr(self, role)]


PILOT_SEEDS = SeedSet('art-keywords', '1', (42042, 42043, 42044), (42142, 42143, 42144))


def screening(value: int) -> Seed:
    """Fixed comparison seed so checkpoints/axes compare fairly."""
    return Seed(int(value), "screening")


def grid(base: int, index: int, stride: int = 100) -> Seed:
    """Variety seed for grids: base + index * stride."""
    return Seed(int(base) + int(index) * int(stride), "grid")


def golden(value: int) -> Seed:
    """Earned golden seed. Construction only; does not write mastery.db."""
    return Seed(int(value), "golden")
