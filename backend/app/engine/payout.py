"""Single payout path for rules version 1.0.

Gross amounts include the stake. A loss returns 0. A jackpot replaces the
ordinary payout and is never added to it.
"""

from collections import Counter

RULES_VERSION = "1.0"
TOTAL_OUTCOMES = 6**6
RTP_NUMERATOR = 485
RTP_DENOMINATOR = 486

BASE_STAKE = {"A": 1, "B": 3, "C": 1}
ORDINARY_GROSS = {"A": 2, "B": 6, "C": 50}
JACKPOT_GROSS = {"A": 10, "B": 64, "C": 60}

DISTRIBUTION = {1: 6, 2: 930, 3: 10_800, 4: 23_400, 5: 10_800, 6: 720}

BET_COUNTS = {
    "A": {"ordinary": 23_250, "jackpot": 6, "loss": 23_400, "gross_sum": 46_560},
    "B": {"ordinary": 15_600, "jackpot": 720, "loss": 30_336, "gross_sum": 139_680},
    "C": {"ordinary": 924, "jackpot": 6, "loss": 45_726, "gross_sum": 46_560},
}

BET_NAMES = {"A": "Variety", "B": "Magic Four", "C": "Magic Pair"}


def validate_dice(dice) -> list[int]:
    if not isinstance(dice, (list, tuple)) or len(dice) != 6:
        raise ValueError("Dice must contain six faces.")
    faces: list[int] = []
    for face in dice:
        if isinstance(face, bool) or not isinstance(face, int) or not 1 <= face <= 6:
            raise ValueError("Each die must be an integer from 1 to 6.")
        faces.append(face)
    return faces


def validate_selection(
    bet_type: str,
    units: int,
    magic: int | None,
    supermagic: int | None,
    normal_magic: int | None,
    *,
    max_units: int,
) -> None:
    if isinstance(units, bool) or not isinstance(units, int) or units < 1:
        raise ValueError("Units must be a positive integer.")
    if units > max_units:
        raise ValueError(f"Units cannot exceed {max_units}.")

    def face(name: str, value: int | None, required: bool) -> None:
        if value is None:
            if required:
                raise ValueError(f"{name} is required.")
            return
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 6:
            raise ValueError(f"{name} must be an integer from 1 to 6.")

    if bet_type == "A":
        if magic is not None or supermagic is not None or normal_magic is not None:
            raise ValueError("Variety does not take a magic number.")
        return
    if bet_type == "B":
        if supermagic is not None or normal_magic is not None:
            raise ValueError("Magic Four takes only one magic number.")
        face("Magic number", magic, True)
        return
    if bet_type == "C":
        if magic is not None:
            raise ValueError("Magic Pair does not take a single magic number.")
        face("Supermagic number", supermagic, True)
        face("Normal magic number", normal_magic, True)
        if supermagic == normal_magic:
            raise ValueError("Supermagic and normal magic numbers must be different.")
        return
    raise ValueError("Unknown bet type.")


def gross_base_payout(
    bet_type: str,
    dice,
    *,
    magic: int | None = None,
    supermagic: int | None = None,
    normal_magic: int | None = None,
) -> int:
    """Gross payout for one base unit. Jackpots replace the ordinary payout."""
    faces = validate_dice(dice)
    counts = Counter(faces)
    distinct = len(counts)

    if bet_type == "A":
        if distinct == 1:
            return 10
        return 0 if distinct == 4 else 2

    if bet_type == "B":
        if distinct == 6:
            return 64
        if distinct == 4 and magic in counts:
            return 6
        return 0

    if bet_type == "C":
        if counts.get(supermagic, 0) == 5 and counts.get(normal_magic, 0) == 1:
            return 60
        return 50 if distinct == 2 else 0

    raise ValueError("Unknown bet type.")


def stake_amount(bet_type: str, units: int) -> int:
    return units * BASE_STAKE[bet_type]


def gross_payout(
    bet_type: str,
    units: int,
    dice,
    *,
    magic: int | None = None,
    supermagic: int | None = None,
    normal_magic: int | None = None,
) -> int:
    return units * gross_base_payout(
        bet_type,
        dice,
        magic=magic,
        supermagic=supermagic,
        normal_magic=normal_magic,
    )
