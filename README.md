# WORLD MEMORY

**A local-first, time-aware memory engine for observations of changing environments.**

WORLD MEMORY v0.2 is a research MVP. It stores structured observations, derives auditable events,
preserves out-of-order data without corrupting the latest state, and exposes uncertainty rather
than pretending that unobserved objects have disappeared.

> **Scope:** this is a memory and temporal-change engine. It does not perform computer vision,
> infer 3D geometry, or identify objects in raw camera frames. An upstream vision system (or a
> human) supplies structured observations and stable entity IDs.

## Features

- Append-only observation and event history.
- SQLite persistence with explicit connection cleanup and transactional writes.
- UTC-normalized, timezone-aware ISO-8601 timestamps.
- Late-arriving observations cannot overwrite newer entity state.
- Position acquisition/loss, movement, attribute, and label change events.
- Strict validation of numeric inputs and confidence values.
- Event queries by scene, entity, time, and result limit.
- CLI and Python API; no runtime dependencies.
- Missing entities are not automatically deleted.

## Install

    python -m venv .venv
    source .venv/bin/activate
    pip install -e ".[dev]"
    pytest

## Python API

    from world_memory import MemoryStore

    store = MemoryStore("world-memory.sqlite", movement_threshold=0.25)
    result = store.observe(
        "living-room",
        [{
            "id": "blue-chair",
            "label": "chair",
            "position": [1.2, 0.0, 2.4],
            "attributes": {"color": "blue", "material": "fabric"},
            "confidence": 0.96,
        }],
        observed_at="2026-01-01T10:00:00Z",
    )
    for event in result.events:
        print(event.kind, event.details)

    chair = store.get_entity("living-room", "blue-chair")
    recent = store.list_events("living-room", entity_id="blue-chair", limit=20)
    history = store.history("living-room", "blue-chair")

## Timestamp contract

observed_at must be a valid ISO-8601 timestamp with an explicit timezone, such as
2026-01-01T10:00:00Z or 2026-01-01T15:30:00+05:30. Values are normalized to UTC before
storage. Naive timestamps are rejected because silently guessing a timezone corrupts ordering.

## Late-arriving observations

All valid observations are retained in history. If an observation is older than the current
entity state's last_seen, the store emits out_of_order_observation and does not change the latest
entity state or its observation count. This prevents state regression while preserving the data.

## Event semantics

- created: first observation for an entity.
- moved: both positions are known and Euclidean distance exceeds the configured threshold.
- position_acquired / position_lost: position becomes known or unknown.
- attributes_changed / label_changed: supplied metadata differs.
- reobserved: no tracked change exceeds configured rules.
- out_of_order_observation: late observation was retained but did not mutate latest state.

Absence from a scene observation is not deletion. It may indicate occlusion or missed detection.

## CLI

Create a JSON observation file with scene_id, observed_at, and objects fields, then run:

    world-memory --db world-memory.sqlite observe observation.json
    world-memory observe observation.json --db world-memory.sqlite
    world-memory entities office --db world-memory.sqlite
    world-memory history office monitor-1 --db world-memory.sqlite
    world-memory events office --since 2026-01-01T09:00:00Z --limit 50

Both placements of --db are supported.

## Limitations

Positions are caller-supplied coordinates. They are not assumed to be metric, globally aligned,
or comparable across cameras. The caller must keep coordinate frames consistent. Identity
association, SLAM, camera calibration, confidence calibration, and multi-agent consistency remain
out of scope. SQLite is intended for local use; distributed write coordination is not provided.

## Roadmap

- [x] Persistent observations and event history
- [x] Position and attribute change detection
- [x] Confidence and uncertainty fields
- [x] CLI and Python API
- [x] Timestamp normalization and out-of-order protection
- [x] Position acquisition/loss events and event query API
- [ ] Observation schema versioning
- [ ] Coordinate-frame metadata and transforms
- [ ] Entity association benchmarks
- [ ] Optional image/video adapter
- [ ] Temporal evaluation suite
- [ ] Multi-camera and multi-agent consistency

## Contributing

See CONTRIBUTING.md. Contributions should include tests and clearly state whether a behavior is
observed, inferred, or unknown.

## License

MIT. See LICENSE.