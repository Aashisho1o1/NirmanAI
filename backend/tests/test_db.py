from backend import db as db_module


def test_init_is_idempotent_and_does_not_overwrite_edits(fresh_db):
    apex = fresh_db.get_profile("apex")
    fresh_db.save_profile(apex.model_copy(update={"crew_size": 99}))
    db_module.init()
    assert fresh_db.get_profile("apex").crew_size == 99
    assert [p.id for p in fresh_db.list_profiles()] == ["apex", "brightgrid"]


def test_switch_active_profile(fresh_db):
    assert fresh_db.active_profile().id == "apex"
    assert fresh_db.set_active_profile("brightgrid").id == "brightgrid"
    assert fresh_db.active_profile().id == "brightgrid"
    assert fresh_db.set_active_profile("nope") is None
    assert fresh_db.active_profile().id == "brightgrid"


def test_cache_respects_ttl(fresh_db):
    fresh_db.cache_put("k", {"a": 1})
    assert fresh_db.cache_get("k", ttl_seconds=60) == {"a": 1}
    assert fresh_db.cache_get("k", ttl_seconds=0) is None
