from world_memory.cli import _parser

def test_database_option_before_and_after_subcommand():
    parser = _parser()
    before = parser.parse_args(["--db", "before.sqlite", "entities", "office"])
    after = parser.parse_args(["entities", "office", "--db", "after.sqlite"])
    assert before.db == "before.sqlite"
    assert after.db == "after.sqlite"

def test_events_command_parses_filters():
    args = _parser().parse_args([
        "events", "office", "--entity-id", "chair",
        "--since", "2026-01-01T10:00:00Z", "--limit", "5"
    ])
    assert args.command == "events"
    assert args.entity_id == "chair"
    assert args.limit == 5
