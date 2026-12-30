from services.api.cache import TTLCache


def test_a_value_is_reused_until_it_expires():
    now = [0]
    cache = TTLCache(ttl=15, clock=lambda: now[0])
    assert cache.get_or_set("key", lambda: "first") == "first"
    now[0] = 14
    assert cache.get_or_set("key", lambda: "second") == "first"
    now[0] = 16
    assert cache.get_or_set("key", lambda: "second") == "second"


def test_clear_forgets_everything():
    cache = TTLCache(ttl=15)
    cache.get_or_set("key", lambda: "first")
    cache.clear()
    assert cache.get_or_set("key", lambda: "second") == "second"


def test_a_value_calculated_while_the_data_changed_is_not_kept():
    cache = TTLCache(ttl=15)

    def compute():
        cache.clear()  # Another request writes while this one is reading.
        return "old"

    assert cache.get_or_set("key", compute) == "old"
    assert cache.get_or_set("key", lambda: "new") == "new"


def test_the_oldest_entry_leaves_when_it_is_full():
    cache = TTLCache(ttl=15, max_entries=2)
    for key in ("a", "b", "c"):
        cache.get_or_set(key, lambda: key)
    assert cache.get_or_set("a", lambda: "again") == "again"
