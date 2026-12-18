import pytest

from app.engine.dice import generate_dice
from app.engine.exposure import PlacedBet, exposure_summary, gross_for_dice, stake_of
from app.engine.payout import gross_base_payout, gross_payout, stake_amount, validate_selection


def test_variety_examples_and_each_distinct_count():
    assert gross_base_payout("A", [4, 4, 4, 4, 4, 4]) == 10
    assert gross_base_payout("A", [1, 2, 3, 4, 5, 6]) == 2
    assert gross_base_payout("A", [1, 1, 2, 3, 4, 4]) == 0
    samples = {
        1: ([1, 1, 1, 1, 1, 1], 10),
        2: ([1, 1, 1, 1, 1, 2], 2),
        3: ([1, 1, 1, 1, 2, 3], 2),
        4: ([1, 1, 1, 2, 3, 4], 0),
        5: ([1, 1, 2, 3, 4, 5], 2),
        6: ([1, 2, 3, 4, 5, 6], 2),
    }
    for distinct, (dice, expected) in samples.items():
        assert len(set(dice)) == distinct
        assert gross_base_payout("A", dice) == expected


def test_magic_four_examples_and_edges():
    assert gross_base_payout("B", [1, 2, 3, 4, 5, 6], magic=5) == 64
    assert gross_base_payout("B", [1, 1, 3, 4, 5, 5], magic=5) == 6
    assert gross_base_payout("B", [1, 1, 2, 3, 4, 4], magic=5) == 0
    assert gross_base_payout("B", [5, 5, 5, 5, 5, 5], magic=5) == 0
    for magic in range(1, 7):
        assert gross_base_payout("B", [1, 2, 3, 4, 5, 6], magic=magic) == 64
        assert gross_base_payout("B", [4, 4, 4, 4, 4, 4], magic=magic) == 0
        others = [face for face in (1, 2, 3, 4) if face != magic][:3]
        present = others + [magic, magic, magic]
        assert len(set(present)) == 4
        assert gross_base_payout("B", present, magic=magic) == 6
    assert gross_base_payout("B", [1, 1, 2, 3, 4, 4], magic=5) == 0


def test_magic_pair_examples_order_and_all_role_pairs():
    jackpot = [2, 2, 2, 2, 2, 5]
    assert gross_base_payout("C", jackpot, supermagic=2, normal_magic=5) == 60
    assert gross_base_payout("C", list(reversed(jackpot)), supermagic=2, normal_magic=5) == 60
    assert gross_base_payout("C", [2, 5, 5, 5, 5, 5], supermagic=2, normal_magic=5) == 50
    assert gross_base_payout("C", [2, 2, 2, 5, 5, 5], supermagic=2, normal_magic=5) == 50
    assert gross_base_payout("C", [1, 1, 1, 1, 1, 6], supermagic=2, normal_magic=5) == 50
    assert gross_base_payout("C", [2, 2, 2, 2, 2, 2], supermagic=2, normal_magic=5) == 0
    assert gross_base_payout("C", [1, 2, 3, 4, 5, 6], supermagic=2, normal_magic=5) == 0
    pairs = [(supermagic, normal) for supermagic in range(1, 7) for normal in range(1, 7) if supermagic != normal]
    assert len(pairs) == 30
    for supermagic, normal in pairs:
        dice = [supermagic, supermagic, supermagic, supermagic, supermagic, normal]
        assert gross_base_payout("C", dice, supermagic=supermagic, normal_magic=normal) == 60
        assert gross_base_payout("C", [dice[5], *dice[:5]], supermagic=supermagic, normal_magic=normal) == 60
        assert gross_base_payout("C", dice, supermagic=normal, normal_magic=supermagic) == 50
    assert gross_base_payout("C", [3, 3, 3, 4, 4, 4], supermagic=1, normal_magic=2) == 50


def test_jackpot_replaces_ordinary_payout():
    assert gross_base_payout("A", [6, 6, 6, 6, 6, 6]) == 10
    assert gross_base_payout("B", [1, 2, 3, 4, 5, 6], magic=1) == 64
    assert gross_base_payout("C", [4, 4, 4, 4, 4, 1], supermagic=4, normal_magic=1) == 60


def test_ten_units_of_magic_four_do_not_round():
    assert stake_amount("B", 10) == 30
    assert gross_payout("B", 10, [1, 1, 3, 4, 5, 5], magic=5) == 60
    assert gross_payout("B", 10, [1, 2, 3, 4, 5, 6], magic=5) == 640
    assert gross_payout("B", 10, [1, 1, 2, 3, 4, 4], magic=5) == 0
    assert all(isinstance(value, int) for value in (30, 60, 640, 0))


def test_selection_rules_reject_bad_parameters():
    validate_selection("A", 1, None, None, None, max_units=10)
    validate_selection("B", 10, 6, None, None, max_units=10)
    validate_selection("C", 1, None, 2, 5, max_units=10)
    with pytest.raises(ValueError):
        validate_selection("C", 1, None, 2, 2, max_units=10)
    with pytest.raises(ValueError):
        validate_selection("C", 1, None, None, 5, max_units=10)
    with pytest.raises(ValueError):
        validate_selection("B", 1, 7, None, None, max_units=10)
    with pytest.raises(ValueError):
        validate_selection("A", 1, 1, None, None, max_units=10)
    with pytest.raises(ValueError):
        validate_selection("D", 1, None, None, None, max_units=10)
    with pytest.raises(ValueError):
        validate_selection("A", 0, None, None, None, max_units=10)
    with pytest.raises(ValueError):
        validate_selection("A", True, None, None, None, max_units=10)
    with pytest.raises(ValueError):
        validate_dice_like()


def validate_dice_like():
    gross_base_payout("A", [1, 2, 3, 4, 5])


def test_shared_book_examples_match_the_spec():
    book = [
        PlacedBet("A", 1),
        PlacedBet("B", 1, magic=5),
        PlacedBet("C", 1, supermagic=2, normal_magic=5),
    ]

    def net(dice):
        return stake_of(book) - gross_for_dice(book, dice)

    assert stake_of(book) == 5
    assert net([1, 2, 3, 4, 5, 6]) == -61
    assert net([4, 4, 4, 4, 4, 4]) == -5
    assert net([1, 1, 1, 1, 1, 6]) == -47
    assert net([2, 2, 2, 2, 2, 5]) == -57
    assert net([1, 1, 3, 4, 5, 5]) == -1
    assert net([1, 1, 2, 3, 4, 4]) == 5
    assert net([1, 1, 1, 2, 2, 3]) == 3
    assert net([1, 2, 3, 4, 5, 5]) == 3
    assert exposure_summary(book)["worst_case_house_net"] == -61


def test_generator_is_one_uniform_draw_per_die(monkeypatch):
    calls = []

    def fake(bound):
        calls.append(bound)
        return len(calls) - 1

    monkeypatch.setattr("app.engine.dice.randbelow", fake)
    assert generate_dice() == [1, 2, 3, 4, 5, 6]
    assert calls == [6, 6, 6, 6, 6, 6]
