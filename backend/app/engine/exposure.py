"""Shared-round exposure over the 462 six-face frequency vectors.

Payout depends only on how many dice show each face. Worst-case house net is
the minimum of stake minus gross payout across those vectors. Expected value
weights each vector by 6! / (c1! ... c6!), not equally.
"""

from dataclasses import dataclass
from math import factorial

from app.engine.payout import BASE_STAKE, gross_payout


@dataclass(frozen=True)
class PlacedBet:
    bet_type: str
    units: int
    magic: int | None = None
    supermagic: int | None = None
    normal_magic: int | None = None


def iter_frequency_vectors(total: int = 6, faces: int = 6):
    def rec(remaining: int, left: int):
        if left == 1:
            yield (remaining,)
            return
        for count in range(remaining + 1):
            for rest in rec(remaining - count, left - 1):
                yield (count,) + rest

    yield from rec(total, faces)


def multiplicity(counts: tuple[int, ...]) -> int:
    weight = factorial(sum(counts))
    for count in counts:
        weight //= factorial(count)
    return weight


def dice_from_counts(counts: tuple[int, ...]) -> list[int]:
    dice: list[int] = []
    for face, count in enumerate(counts, start=1):
        dice.extend([face] * count)
    if len(dice) != 6:
        raise ValueError("Frequency vector must sum to six.")
    return dice


def stake_of(bets: list[PlacedBet]) -> int:
    return sum(bet.units * BASE_STAKE[bet.bet_type] for bet in bets)


def gross_for_dice(bets: list[PlacedBet], dice) -> int:
    return sum(
        gross_payout(
            bet.bet_type,
            bet.units,
            dice,
            magic=bet.magic,
            supermagic=bet.supermagic,
            normal_magic=bet.normal_magic,
        )
        for bet in bets
    )


def exposure_summary(bets: list[PlacedBet]) -> dict:
    stake = stake_of(bets)
    worst: int | None = None
    weighted_house_net = 0
    weighted_gross = 0
    outcomes = 0
    for counts in iter_frequency_vectors():
        weight = multiplicity(counts)
        gross = gross_for_dice(bets, dice_from_counts(counts))
        net = stake - gross
        if worst is None or net < worst:
            worst = net
        weighted_house_net += net * weight
        weighted_gross += gross * weight
        outcomes += weight
    worst_net = 0 if worst is None else worst
    return {
        "total_stake": stake,
        "worst_case_house_net": worst_net,
        "worst_case_loss": max(0, -worst_net),
        "weighted_house_net_sum": weighted_house_net,
        "weighted_gross_sum": weighted_gross,
        "outcomes": outcomes,
    }
