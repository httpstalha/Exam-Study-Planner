"""Environment-driven defaults (no secrets required)."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    default_curriculum: str = "mdcat"
    default_minutes_per_day: int = 240
    revision_reserve_fraction: float = 0.15
    max_block_minutes: int = 120
    min_block_minutes: int = 25

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            default_curriculum=os.getenv("PARHLO_CURRICULUM", "mdcat"),
            default_minutes_per_day=int(os.getenv("PARHLO_MINUTES_PER_DAY", "240")),
            revision_reserve_fraction=float(os.getenv("PARHLO_REVISION_FRACTION", "0.15")),
            max_block_minutes=int(os.getenv("PARHLO_MAX_BLOCK_MINUTES", "120")),
            min_block_minutes=int(os.getenv("PARHLO_MIN_BLOCK_MINUTES", "25")),
        )
