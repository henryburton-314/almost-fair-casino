from app.config import Settings
from app.engine.payout import (
    BASE_STAKE,
    BET_COUNTS,
    BET_NAMES,
    DISTRIBUTION,
    JACKPOT_GROSS,
    ORDINARY_GROSS,
    RTP_DENOMINATOR,
    RTP_NUMERATOR,
    RULES_VERSION,
    TOTAL_OUTCOMES,
)


def build_rules(settings: Settings) -> dict:
    def bet(code: str, ordinary: str, jackpot: str, loss: str, requires_magic: bool, requires_pair: bool) -> dict:
        counts = BET_COUNTS[code]
        return {
            "code": code,
            "name": BET_NAMES[code],
            "base_stake": BASE_STAKE[code],
            "ordinary_gross": ORDINARY_GROSS[code],
            "jackpot_gross": JACKPOT_GROSS[code],
            "ordinary_condition": ordinary,
            "jackpot_condition": jackpot,
            "loss_condition": loss,
            "ordinary_outcomes": counts["ordinary"],
            "jackpot_outcomes": counts["jackpot"],
            "loss_outcomes": counts["loss"],
            "requires_magic": requires_magic,
            "requires_pair": requires_pair,
        }

    return {
        "rules_version": RULES_VERSION,
        "dice_count": 6,
        "faces": [1, 2, 3, 4, 5, 6],
        "total_outcomes": TOTAL_OUTCOMES,
        "rtp_numerator": RTP_NUMERATOR,
        "rtp_denominator": RTP_DENOMINATOR,
        "house_edge_numerator": 1,
        "house_edge_denominator": RTP_DENOMINATOR,
        "demo_credits": True,
        "redeemable": False,
        "cash_value": False,
        "betting_seconds": settings.betting_seconds,
        "result_seconds": settings.result_seconds,
        "max_units": settings.max_units,
        "unit_choices": [1, 2, 5, 10],
        "max_user_stake_per_round": settings.max_user_stake_per_round,
        "distribution": [
            {"distinct": distinct, "outcomes": outcomes} for distinct, outcomes in sorted(DISTRIBUTION.items())
        ],
        "bets": [
            bet(
                "A",
                "Exactly 2, 3, 5, or 6 distinct values",
                "All six dice show the same value",
                "Exactly 4 distinct values",
                False,
                False,
            ),
            bet(
                "B",
                "Exactly 4 distinct values, including the selected magic number",
                "All six dice show different values",
                "Every other result",
                True,
                False,
            ),
            bet(
                "C",
                "Exactly 2 distinct values, whatever they are",
                "Five dice show the supermagic number and one shows the normal magic number",
                "Any result that does not have exactly 2 distinct values",
                False,
                True,
            ),
        ],
    }
