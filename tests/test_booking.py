from concurrent.futures import ThreadPoolExecutor
from bookit.booking import book_naive, book_safe
from bookit.errors import SoldOut
from tests.conftest import confirmed_count


def _try(fn, engine, uid):
    try:
        fn(engine, tier_id=1, user_id=uid, qty=1, race_delay=0.2)
        return True
    except SoldOut:
        return False


def test_naive_oversells_the_last_seat(seed_one_seat):
    eng = seed_one_seat
    with ThreadPoolExecutor(max_workers=2) as ex:
        list(ex.map(lambda uid: _try(book_naive, eng, uid), [1, 2]))
    # BUG: 2 tickets sold for a 1-seat tier.
    assert confirmed_count(eng, 1) == 2


def test_safe_never_oversells(seed_one_seat):
    eng = seed_one_seat
    with ThreadPoolExecutor(max_workers=2) as ex:
        results = list(ex.map(lambda uid: _try(book_safe, eng, uid), [1, 2]))
    assert confirmed_count(eng, 1) == 1     # exactly one seat sold
    assert sorted(results) == [False, True] # one buyer wins, one gets SoldOut
