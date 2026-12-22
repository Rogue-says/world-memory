import pytest

from world_memory import MemoryStore


def test_create_then_detect_move_and_attribute_change(tmp_path):
    store = MemoryStore(tmp_path / "memory.db", movement_threshold=0.2)
    first = store.observe("room", [
        {"id": "chair", "label": "chair", "position": [0, 0, 0],
         "attributes": {"color": "blue"}, "confidence": 0.9}
    ], observed_at="2026-01-01T10:00:00Z")
    assert [e.kind for e in first.events] == ["created"]

    second = store.observe("room", [
        {"id": "chair", "label": "chair", "position": [1, 0, 0],
         "attributes": {"color": "red"}, "confidence": 0.8}
    ], observed_at="2026-01-01T11:00:00Z")
    assert {e.kind for e in second.events} == {"moved", "attributes_changed"}

    state = store.get_entity("room", "chair")
    assert state.position == (1.0, 0.0, 0.0)
    assert state.observation_count == 2
    assert state.confidence == 0.8


def test_absence_does_not_delete_entity(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")
    store.observe("room", [{"id": "table", "label": "table"}],
                  observed_at="2026-01-01T10:00:00Z")
    store.observe("room", [], observed_at="2026-01-01T11:00:00Z")
    state = store.get_entity("room", "table")
    assert state is not None
    assert state.last_seen == "2026-01-01T10:00:00Z"
    assert state.observation_count == 1


def test_duplicate_ids_rejected_without_partial_write(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")
    with pytest.raises(ValueError, match="duplicate"):
        store.observe("room", [
            {"id": "x", "label": "one"},
            {"id": "x", "label": "two"},
        ], observed_at="2026-01-01T10:00:00Z")
    assert store.list_entities("room") == []


@pytest.mark.parametrize("confidence", [-0.1, 1.1, float("nan")])
def test_invalid_confidence_rejected(tmp_path, confidence):
    store = MemoryStore(tmp_path / "memory.db")
    with pytest.raises(ValueError):
        store.observe("room", [{"id": "x", "label": "thing", "confidence": confidence}],
                      observed_at="2026-01-01T10:00:00Z")


def test_reobservation_event_when_no_change(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")
    obj = {"id": "lamp", "label": "lamp", "position": [1, 2, 3]}
    store.observe("room", [obj], observed_at="2026-01-01T10:00:00Z")
    result = store.observe("room", [obj], observed_at="2026-01-01T10:01:00Z")
    assert [e.kind for e in result.events] == ["reobserved"]


def test_history_contains_observations_and_events(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")
    store.observe("room", [{"id": "plant", "label": "plant"}],
                  observed_at="2026-01-01T10:00:00Z")
    history = store.history("room", "plant")
    assert len(history["observations"]) == 1
    assert history["events"][0]["kind"] == "created"
