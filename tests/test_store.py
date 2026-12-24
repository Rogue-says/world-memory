import pytest
from world_memory import MemoryStore

def test_create_move_and_attribute_change(tmp_path):
    store = MemoryStore(tmp_path / "memory.db", movement_threshold=0.2)
    first = store.observe("room", [{"id":"chair","label":"chair","position":[0,0,0],
        "attributes":{"color":"blue"},"confidence":0.9}], observed_at="2026-01-01T10:00:00Z")
    assert [e.kind for e in first.events] == ["created"]
    second = store.observe("room", [{"id":"chair","label":"chair","position":[1,0,0],
        "attributes":{"color":"red"},"confidence":0.8}], observed_at="2026-01-01T11:00:00Z")
    assert {e.kind for e in second.events} == {"moved", "attributes_changed"}
    state = store.get_entity("room", "chair")
    assert state.position == (1.0,0.0,0.0) and state.observation_count == 2

def test_absence_does_not_delete(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")
    store.observe("room",[{"id":"table","label":"table"}],observed_at="2026-01-01T10:00:00Z")
    store.observe("room",[],observed_at="2026-01-01T11:00:00Z")
    state = store.get_entity("room","table")
    assert state.last_seen == "2026-01-01T10:00:00.000000Z" and state.observation_count == 1

def test_duplicate_ids_rejected_without_partial_write(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")
    with pytest.raises(ValueError, match="duplicate"):
        store.observe("room",[{"id":"x","label":"one"},{"id":"x","label":"two"}],
                      observed_at="2026-01-01T10:00:00Z")
    assert store.list_entities("room") == []

@pytest.mark.parametrize("confidence",[-0.1,1.1,float("nan"),True])
def test_invalid_confidence(tmp_path,confidence):
    store=MemoryStore(tmp_path/"memory.db")
    with pytest.raises(ValueError):
        store.observe("room",[{"id":"x","label":"x","confidence":confidence}],
                      observed_at="2026-01-01T10:00:00Z")

@pytest.mark.parametrize("position",[[True,0,0],["1",0,0],[float("inf"),0,0]])
def test_invalid_position_coordinates(tmp_path,position):
    store=MemoryStore(tmp_path/"memory.db")
    with pytest.raises(ValueError,match="position coordinates"):
        store.observe("room",[{"id":"x","label":"x","position":position}],
                      observed_at="2026-01-01T10:00:00Z")

@pytest.mark.parametrize("timestamp",["yesterday","2026-01-01T10:00:00",""])
def test_invalid_timestamp(tmp_path,timestamp):
    store=MemoryStore(tmp_path/"memory.db")
    with pytest.raises(ValueError):
        store.observe("room",[{"id":"x","label":"x"}],observed_at=timestamp)

def test_timezone_normalization(tmp_path):
    result=MemoryStore(tmp_path/"memory.db").observe("room",[{"id":"x","label":"x"}],
        observed_at="2026-01-01T15:30:00+05:30")
    assert result.observed_at == "2026-01-01T10:00:00.000000Z"

def test_late_observation_does_not_regress_latest_state(tmp_path):
    store=MemoryStore(tmp_path/"memory.db")
    store.observe("room",[{"id":"chair","label":"chair","position":[3,0,0]}],
                  observed_at="2026-01-01T11:00:00Z")
    late=store.observe("room",[{"id":"chair","label":"chair","position":[1,0,0]}],
                       observed_at="2026-01-01T10:00:00Z")
    state=store.get_entity("room","chair")
    assert state.position == (3.0,0.0,0.0)
    assert state.observation_count == 1
    assert late.events[0].kind == "out_of_order_observation"
    assert len(store.history("room","chair")["observations"]) == 2

def test_position_acquired_and_lost(tmp_path):
    store=MemoryStore(tmp_path/"memory.db")
    store.observe("room",[{"id":"x","label":"x"}],observed_at="2026-01-01T10:00:00Z")
    got=store.observe("room",[{"id":"x","label":"x","position":[1,2,3]}],
                      observed_at="2026-01-01T10:01:00Z")
    lost=store.observe("room",[{"id":"x","label":"x"}],observed_at="2026-01-01T10:02:00Z")
    assert got.events[0].kind == "position_acquired"
    assert lost.events[0].kind == "position_lost"

def test_history_sorted_by_event_time(tmp_path):
    store=MemoryStore(tmp_path/"memory.db")
    store.observe("room",[{"id":"x","label":"x"}],observed_at="2026-01-01T11:00:00Z")
    store.observe("room",[{"id":"x","label":"x"}],observed_at="2026-01-01T10:00:00Z")
    times=[x["observed_at"] for x in store.history("room","x")["observations"]]
    assert times == sorted(times)

def test_list_events_filters_and_limits(tmp_path):
    store=MemoryStore(tmp_path/"memory.db")
    store.observe("room",[{"id":"a","label":"a"}],observed_at="2026-01-01T10:00:00Z")
    store.observe("room",[{"id":"b","label":"b"}],observed_at="2026-01-01T11:00:00Z")
    assert store.list_events("room",entity_id="b",since="2026-01-01T10:30:00Z")[0].entity_id == "b"
    assert store.list_events("room",limit=1)[0].entity_id == "b"
    with pytest.raises(ValueError):
        store.list_events("room",limit=0)

def test_reobserved_event(tmp_path):
    store=MemoryStore(tmp_path/"memory.db")
    obj={"id":"lamp","label":"lamp","position":[1,2,3]}
    store.observe("room",[obj],observed_at="2026-01-01T10:00:00Z")
    result=store.observe("room",[obj],observed_at="2026-01-01T10:01:00Z")
    assert [e.kind for e in result.events] == ["reobserved"]

def test_history_payload(tmp_path):
    store=MemoryStore(tmp_path/"memory.db")
    store.observe("room",[{"id":"plant","label":"plant"}],observed_at="2026-01-01T10:00:00Z")
    history=store.history("room","plant")
    assert len(history["observations"]) == 1 and history["events"][0]["kind"] == "created"
