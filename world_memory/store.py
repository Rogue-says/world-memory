"""SQLite-backed observation history and conservative change detection."""

from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path
from typing import Any, Iterable

from .models import EntityState, Event, ObservationResult


class MemoryStore:
    """Persist structured observations and derive auditable temporal events.

    Entity IDs are supplied by the caller and are scoped to a scene. Missing entities are
    never automatically deleted because absence can be caused by occlusion or missed detection.
    """

    def __init__(self, database: str | Path = "world-memory.sqlite", *, movement_threshold: float = 0.25):
        if movement_threshold < 0:
            raise ValueError("movement_threshold must be non-negative")
        self.database = str(database)
        self.movement_threshold = float(movement_threshold)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.database)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _initialize(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS entities (
                    scene_id TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    label TEXT NOT NULL,
                    position_json TEXT,
                    attributes_json TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    first_seen TEXT NOT NULL,
                    last_seen TEXT NOT NULL,
                    observation_count INTEGER NOT NULL,
                    PRIMARY KEY (scene_id, entity_id)
                );
                CREATE TABLE IF NOT EXISTS observations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    scene_id TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    label TEXT NOT NULL,
                    position_json TEXT,
                    attributes_json TEXT NOT NULL,
                    confidence REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_observations_entity_time
                    ON observations(scene_id, entity_id, observed_at);
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    scene_id TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    details_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_events_entity_time
                    ON events(scene_id, entity_id, observed_at);
                """
            )

    @staticmethod
    def _validate_object(item: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(item, dict):
            raise TypeError("each object observation must be a dictionary")
        entity_id = item.get("id")
        label = item.get("label")
        if not isinstance(entity_id, str) or not entity_id.strip():
            raise ValueError("object 'id' must be a non-empty string")
        if not isinstance(label, str) or not label.strip():
            raise ValueError(f"object {entity_id!r} needs a non-empty 'label'")
        confidence = item.get("confidence", 1.0)
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            raise ValueError("confidence must be a number between 0 and 1")
        confidence = float(confidence)
        if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
            raise ValueError("confidence must be a finite number between 0 and 1")
        position = item.get("position")
        if position is not None:
            if not isinstance(position, (list, tuple)) or len(position) != 3:
                raise ValueError("position must be null or a 3-element [x, y, z] sequence")
            position = tuple(float(v) for v in position)
            if not all(math.isfinite(v) for v in position):
                raise ValueError("position coordinates must be finite numbers")
        attributes = item.get("attributes", {})
        if not isinstance(attributes, dict):
            raise ValueError("attributes must be a JSON object")
        # Ensure values are JSON serializable before opening the transaction.
        json.dumps(attributes, allow_nan=False)
        return {
            "id": entity_id.strip(),
            "label": label.strip(),
            "position": position,
            "attributes": attributes,
            "confidence": confidence,
        }

    @staticmethod
    def _distance(a: tuple[float, ...] | None, b: tuple[float, ...] | None) -> float | None:
        if a is None or b is None:
            return None
        return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))

    @staticmethod
    def _row_to_state(row: sqlite3.Row) -> EntityState:
        pos = json.loads(row["position_json"]) if row["position_json"] else None
        return EntityState(
            scene_id=row["scene_id"],
            entity_id=row["entity_id"],
            label=row["label"],
            position=tuple(pos) if pos is not None else None,
            attributes=json.loads(row["attributes_json"]),
            confidence=row["confidence"],
            first_seen=row["first_seen"],
            last_seen=row["last_seen"],
            observation_count=row["observation_count"],
        )

    def observe(
        self,
        scene_id: str,
        objects: Iterable[dict[str, Any]],
        *,
        observed_at: str,
    ) -> ObservationResult:
        if not isinstance(scene_id, str) or not scene_id.strip():
            raise ValueError("scene_id must be a non-empty string")
        if not isinstance(observed_at, str) or not observed_at.strip():
            raise ValueError("observed_at must be a non-empty ISO-8601 timestamp string")
        normalized = [self._validate_object(x) for x in objects]
        ids = [x["id"] for x in normalized]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate entity IDs in one observation are not allowed")

        created_events: list[Event] = []
        with self._connect() as conn:
            for obj in normalized:
                old = conn.execute(
                    "SELECT * FROM entities WHERE scene_id=? AND entity_id=?",
                    (scene_id, obj["id"]),
                ).fetchone()
                pos_json = json.dumps(obj["position"]) if obj["position"] is not None else None
                attrs_json = json.dumps(obj["attributes"], sort_keys=True, allow_nan=False)
                conn.execute(
                    """INSERT INTO observations
                       (scene_id, entity_id, observed_at, label, position_json, attributes_json, confidence)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (scene_id, obj["id"], observed_at, obj["label"], pos_json, attrs_json, obj["confidence"]),
                )

                if old is None:
                    kind = "created"
                    details = {"label": obj["label"], "position": obj["position"]}
                    conn.execute(
                        """INSERT INTO entities VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (scene_id, obj["id"], obj["label"], pos_json, attrs_json, obj["confidence"],
                         observed_at, observed_at, 1),
                    )
                else:
                    old_pos = json.loads(old["position_json"]) if old["position_json"] else None
                    old_pos = tuple(old_pos) if old_pos is not None else None
                    new_pos = obj["position"]
                    distance = self._distance(old_pos, new_pos)
                    label_changed = old["label"] != obj["label"]
                    attributes_changed = json.loads(old["attributes_json"]) != obj["attributes"]
                    moved = distance is not None and distance > self.movement_threshold

                    changes = []
                    if moved:
                        changes.append(("moved", {"from": old_pos, "to": new_pos, "distance": distance}))
                    if attributes_changed:
                        changes.append(("attributes_changed", {
                            "from": json.loads(old["attributes_json"]), "to": obj["attributes"]
                        }))
                    if label_changed:
                        changes.append(("label_changed", {"from": old["label"], "to": obj["label"]}))
                    if not changes:
                        changes.append(("reobserved", {"note": "No change detected above configured thresholds."}))

                    conn.execute(
                        """UPDATE entities SET label=?, position_json=?, attributes_json=?, confidence=?,
                           last_seen=?, observation_count=observation_count+1
                           WHERE scene_id=? AND entity_id=?""",
                        (obj["label"], pos_json, attrs_json, obj["confidence"], observed_at, scene_id, obj["id"]),
                    )
                    for event_kind, event_details in changes:
                        cur = conn.execute(
                            """INSERT INTO events(scene_id, entity_id, kind, observed_at, details_json)
                               VALUES (?, ?, ?, ?, ?)""",
                            (scene_id, obj["id"], event_kind, observed_at,
                             json.dumps(event_details, sort_keys=True)),
                        )
                        created_events.append(Event(cur.lastrowid, scene_id, obj["id"], event_kind,
                                                    observed_at, event_details))
                    continue

                cur = conn.execute(
                    """INSERT INTO events(scene_id, entity_id, kind, observed_at, details_json)
                       VALUES (?, ?, ?, ?, ?)""",
                    (scene_id, obj["id"], kind, observed_at, json.dumps(details, sort_keys=True)),
                )
                created_events.append(Event(cur.lastrowid, scene_id, obj["id"], kind, observed_at, details))

        return ObservationResult(scene_id, observed_at, tuple(created_events), tuple(ids))

    def get_entity(self, scene_id: str, entity_id: str) -> EntityState | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM entities WHERE scene_id=? AND entity_id=?", (scene_id, entity_id)
            ).fetchone()
        return self._row_to_state(row) if row else None

    def list_entities(self, scene_id: str) -> list[EntityState]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM entities WHERE scene_id=? ORDER BY entity_id", (scene_id,)
            ).fetchall()
        return [self._row_to_state(row) for row in rows]

    def history(self, scene_id: str, entity_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            observations = conn.execute(
                """SELECT observed_at, label, position_json, attributes_json, confidence
                   FROM observations WHERE scene_id=? AND entity_id=? ORDER BY id""",
                (scene_id, entity_id),
            ).fetchall()
            events = conn.execute(
                """SELECT id, kind, observed_at, details_json FROM events
                   WHERE scene_id=? AND entity_id=? ORDER BY id""",
                (scene_id, entity_id),
            ).fetchall()
        return {
            "observations": [
                {"observed_at": r["observed_at"], "label": r["label"],
                 "position": json.loads(r["position_json"]) if r["position_json"] else None,
                 "attributes": json.loads(r["attributes_json"]), "confidence": r["confidence"]}
                for r in observations
            ],
            "events": [
                {"id": r["id"], "kind": r["kind"], "observed_at": r["observed_at"],
                 "details": json.loads(r["details_json"])}
                for r in events
            ],
        }
