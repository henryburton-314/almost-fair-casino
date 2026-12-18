from secrets import randbelow


def generate_dice() -> list[int]:
    """Six independent uniform faces. Server-side only, once per committed roll."""
    return [1 + randbelow(6) for _ in range(6)]
