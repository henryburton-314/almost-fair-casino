from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment overrides use the field name, for example BETTING_SECONDS."""

    model_config = SettingsConfigDict(extra="ignore")

    database_url: str | None = None
    session_secret: str | None = None
    auto_advance: bool = True
    auto_dealer: bool = True
    betting_seconds: int = 15
    result_seconds: int = 5
    roll_delay_seconds: float = 1.5
    initial_balance: int = 1000
    max_units: int = 10
    max_user_stake_per_round: int = 100
    max_worst_case_loss: int = 100_000
    rules_version: str = "1.0"
    dealer_username: str = "dealer"
    dealer_password: str = "dealer-demo"
    admin_username: str = "admin"
    admin_password: str = "admin-demo"
