# WORLD MEMORY

**A local-first, time-aware memory engine for observations of changing environments.**

WORLD MEMORY v0.1 is a research MVP. It stores observations of named entities in a scene,
tracks changes between observations, preserves history, and exposes uncertainty rather than
pretending that unobserved objects have disappeared.

> **Scope:** this release is a memory and temporal-change engine. It does not perform computer
> vision, infer 3D geometry, or identify objects in raw camera frames. An upstream vision system
> (or a human) supplies structured observations.

## Why this project?

Many systems can describe a single image. A harder and useful problem is maintaining a
verifiable record across multiple observations: what was seen, when it was seen, what changed,
and what remains unknown.

WORLD MEMORY explores that problem with a small, inspectable foundation:

- append-only observation and event history;
- stable entity identifiers within a scene;
- position and attribute change detection;
- explicit confidence values;
- no deletion inference from absence;
- SQLite persistence with no cloud dependency.

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Quick start

```python
from world_memory import MemoryStore

store = MemoryStore("world-memory.sqlite")

store.observe(
    "living-room",
    [
        {
            "id": "blue-chair",
            "label": "chair",
            "position": [1.2, 0.0, 2.4],
            "attributes": {"color": "blue", "material": "fabric"},
            "confidence": 0.96,
        },
        {
            "id": "table-1",
            "label": "table",
            "position": [0.0, 0.0, 1.0],
            "confidence": 0.88,
        },
    ],
    observed_at="2026-01-01T10:00:00Z",
)

result = store.observe(
    "living-room",
    [
        {
            "id": "blue-chair",
            "label": "chair",
            "position": [1.8, 0.0, 2.4],
            "attributes": {"color": "blue", "material": "fabric"},
            "confidence": 0.94,
        },
    ],
    observed_at="2026-01-01T11:00:00Z",
)

for event in result.events:
    print(event.kind, event.entity_id, event.details)

# The table is not declared deleted: it simply was not present in this observation.
print(store.get_entity("living-room", "table-1"))
```

## CLI

Create a JSON observation file:

```json
{
  "scene_id": "office",
  "observed_at": "2026-01-01T09:30:00Z",
  "objects": [
    {
      "id": "monitor-1",
      "label": "monitor",
      "position": [0.0, 1.2, 0.5],
      "attributes": {"powered": true},
      "confidence": 0.98
    }
  ]
}
```

Ingest it:

```bash
world-memory observe observation.json --db world-memory.sqlite
world-memory entities office --db world-memory.sqlite
world-memory history office monitor-1 --db world-memory.sqlite
```

## Data model and semantics

- **Scene:** a named environment or coordinate frame.
- **Entity:** a stable caller-provided ID within a scene.
- **Observation:** one timestamped sighting with optional position, attributes, and confidence.
- **Event:** a derived transition (`created`, `moved`, `attributes_changed`, `label_changed`,
  `unchanged`, or `reobserved`).

Positions are caller-supplied coordinates. v0.1 does not claim they are metric, globally aligned,
or comparable across cameras. The caller must keep coordinate frames consistent.

Absence is **not** deletion. If an entity is missing from a later observation, its last known
state remains available with its last-seen timestamp. Occlusion, camera movement, and detection
failure make disappearance ambiguous.

## Current limitations

1. No image/video ingestion or object detection.
2. No automatic entity re-identification; callers supply stable IDs.
3. No SLAM, camera calibration, metric reconstruction, or coordinate-frame alignment.
4. No probabilistic data association; confidence is stored, not calibrated.
5. Movement detection uses a configurable Euclidean threshold.
6. SQLite is intended for a single local process in this MVP.

These limitations are deliberate. The first milestone isolates memory semantics from perception
so they can be tested independently.

## Roadmap

- [x] Persistent observations and event history
- [x] Position and attribute change detection
- [x] Confidence and uncertainty fields
- [x] CLI and Python API
- [ ] Observation schema versioning
- [ ] Coordinate-frame metadata and transforms
- [ ] Entity association benchmarks
- [ ] Image/video adapter (optional plugin)
- [ ] Temporal query and evaluation suite
- [ ] Multi-camera and multi-agent consistency

## Research questions

- How should an agent distinguish object motion from camera motion?
- How should entity identity persist through occlusion and viewpoint changes?
- How should confidence be calibrated and propagated over time?
- What is the right benchmark for useful, persistent spatial memory?

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Contributions should include tests and clearly state
whether a behavior is observed, inferred, or unknown.

## License

MIT. See [LICENSE](LICENSE).
