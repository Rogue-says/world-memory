"""Typed public models for WORLD MEMORY."""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class EntityState:
    scene_id: str
    entity_id: str
    label: str
    position: tuple[float, float, float] | None
    attributes: dict[str, Any]
    confidence: float
    first_seen: str
    last_seen: str
    observation_count: int


@dataclass(frozen=True)
class Event:
    id: int
    scene_id: str
    entity_id: str
    kind: str
    observed_at: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ObservationResult:
    scene_id: str
    observed_at: str
    events: tuple[Event, ...]
    observed_entity_ids: tuple[str, ...]
