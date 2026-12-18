from collections import Counter
from itertools import product

from app.engine.exposure import (
    PlacedBet,
    exposure_summary,
    gross_for_dice,
    iter_frequency_vectors,
    multiplicity,
    stake_of,
)
from app.engine.payout import (
    BASE_STAKE,
    BET_COUNTS,
    DISTRIBUTION,
    JACKPOT_GROSS,
    ORDINARY_GROSS,
    TOTAL_OUTCOMES,
    gross_base_payout,
)

ALL_DICE = list(product(range(1, 7), repeat=6))


def _classify(base: int, bet_type: str) -> str:
    if base == JACKPOT_GROSS[bet_type]:
        return "jackpot"
    if base == ORDINARY_GROSS[bet_type]:
        return "ordinary"
    if base == 0:
        return "loss"
    raise AssertionError(f"Unexpected payout {base} for {bet_type}")


def test_distinct_value_distribution_is_exact():
    assert len(ALL_DICE) == TOTAL_OUTCOMES == 46_656
    tally = Counter(len(set(dice)) for dice in ALL_DICE)
    assert dict(tally) == DISTRIBUTION
    assert sum(DISTRIBUTION.values()) == TOTAL_OUTCOMES


def test_frequency_vectors_cover_every_ordered_outcome_once():
    vectors = list(iter_frequency_vectors())
    assert len(vectors) == 462
    assert sum(multiplicity(counts) for counts in vectors) == TOTAL_OUTCOMES


def _tally(bet_type: str, **magic):
    counts = Counter()
    gross = 0
    for dice in ALL_DICE:
        base = gross_base_payout(bet_type, dice, **magic)
        counts[_classify(base, bet_type)] += 1
        gross += base
    return counts, gross


def test_published_paytables_and_integer_rtp():
    cases = [("A", {})]
    cases += [("B", {"magic": magic}) for magic in range(1, 7)]
    cases += [
        ("C", {"supermagic": supermagic, "normal_magic": normal})
        for supermagic in range(1, 7)
        for normal in range(1, 7)
        if supermagic != normal
    ]
    assert len(cases) == 1 + 6 + 30
    for bet_type, magic in cases:
        counts, gross = _tally(bet_type, **magic)
        published = BET_COUNTS[bet_type]
        assert counts["ordinary"] == published["ordinary"]
        assert counts["jackpot"] == published["jackpot"]
        assert counts["loss"] == published["loss"]
        assert gross == published["gross_sum"]
        assert counts["ordinary"] + counts["jackpot"] + counts["loss"] == TOTAL_OUTCOMES
        stake = BASE_STAKE[bet_type]
        assert gross * 486 == TOTAL_OUTCOMES * stake * 485


def test_vector_exposure_matches_ordered_brute_force():
    books = [
        [
            PlacedBet("A", 1),
            PlacedBet("B", 1, magic=5),
            PlacedBet("C", 1, supermagic=2, normal_magic=5),
        ],
        [
            PlacedBet("A", 2),
            PlacedBet("B", 1, magic=3),
            PlacedBet("C", 4, supermagic=6, normal_magic=1),
        ],
    ]
    for book in books:
        summary = exposure_summary(book)
        stake = stake_of(book)
        worst = None
        gross_sum = 0
        house_sum = 0
        for dice in ALL_DICE:
            gross = gross_for_dice(book, dice)
            net = stake - gross
            gross_sum += gross
            house_sum += net
            if worst is None or net < worst:
                worst = net
        assert summary["outcomes"] == TOTAL_OUTCOMES
        assert summary["worst_case_house_net"] == worst
        assert summary["weighted_gross_sum"] == gross_sum
        assert summary["weighted_house_net_sum"] == house_sum

    one_each = books[0]
    assert stake_of(one_each) == 5
    assert exposure_summary(one_each)["weighted_house_net_sum"] == 5 * TOTAL_OUTCOMES // 486
