"""Command-line interface."""
import argparse
import json
from pathlib import Path
from .store import MemoryStore

def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="world-memory", description="Time-aware spatial memory")
    parser.add_argument("--db", default="world-memory.sqlite", help="SQLite database path")
    sub = parser.add_subparsers(dest="command", required=True)
    observe = sub.add_parser("observe", help="ingest a JSON observation")
    observe.add_argument("file", type=Path)
    observe.add_argument("--db", default=argparse.SUPPRESS, help="SQLite database path")
    entities = sub.add_parser("entities", help="list remembered entities in a scene")
    entities.add_argument("scene_id")
    entities.add_argument("--db", default=argparse.SUPPRESS, help="SQLite database path")
    history = sub.add_parser("history", help="show observation and event history")
    history.add_argument("scene_id")
    history.add_argument("entity_id")
    history.add_argument("--db", default=argparse.SUPPRESS, help="SQLite database path")
    events = sub.add_parser("events", help="list recent events in a scene")
    events.add_argument("scene_id")
    events.add_argument("--entity-id")
    events.add_argument("--since", help="timezone-aware ISO-8601 timestamp")
    events.add_argument("--limit", type=int, default=100)
    events.add_argument("--db", default=argparse.SUPPRESS, help="SQLite database path")
    return parser

def main() -> None:
    args = _parser().parse_args()
    store = MemoryStore(args.db)
    if args.command == "observe":
        payload = json.loads(args.file.read_text(encoding="utf-8"))
        result = store.observe(payload["scene_id"], payload["objects"], observed_at=payload["observed_at"])
        print(json.dumps({"scene_id": result.scene_id, "observed_at": result.observed_at,
            "events": [{"entity_id": e.entity_id, "kind": e.kind, "details": e.details}
                       for e in result.events]}, indent=2))
    elif args.command == "entities":
        print(json.dumps([vars(x) for x in store.list_entities(args.scene_id)], indent=2))
    elif args.command == "history":
        print(json.dumps(store.history(args.scene_id, args.entity_id), indent=2))
    elif args.command == "events":
        print(json.dumps([{"id": e.id, "entity_id": e.entity_id, "kind": e.kind,
            "observed_at": e.observed_at, "details": e.details}
            for e in store.list_events(args.scene_id, entity_id=args.entity_id,
                                       since=args.since, limit=args.limit)], indent=2))

if __name__ == "__main__":
    main()
