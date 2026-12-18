from sqlalchemy import CheckConstraint, Column, ForeignKey, Integer, String, Text, UniqueConstraint

from app.database import Base, UTCDateTime


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('player', 'dealer', 'admin')", name="ck_user_role"),
        CheckConstraint("status IN ('active')", name="ck_user_status"),
    )

    id = Column(Integer, primary_key=True)
    username = Column(String(20), nullable=False, unique=True)
    password_hash = Column(String(200), nullable=False)
    role = Column(String(16), nullable=False)
    status = Column(String(16), nullable=False, default="active")
    created_at = Column(UTCDateTime, nullable=False)


class Wallet(Base):
    __tablename__ = "wallets"
    __table_args__ = (CheckConstraint("integer_balance >= 0", name="ck_wallet_balance_nonnegative"),)

    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    integer_balance = Column(Integer, nullable=False)
    updated_at = Column(UTCDateTime, nullable=False)


class Round(Base):
    __tablename__ = "rounds"
    __table_args__ = (
        CheckConstraint(
            "status IN ('OPEN', 'LOCKED', 'ROLLING', 'SETTLED', 'COMPLETE', 'CANCELLED')",
            name="ck_round_status",
        ),
        CheckConstraint(
            "("
            "die_1 IS NULL AND die_2 IS NULL AND die_3 IS NULL AND "
            "die_4 IS NULL AND die_5 IS NULL AND die_6 IS NULL"
            ") OR ("
            "die_1 BETWEEN 1 AND 6 AND die_2 BETWEEN 1 AND 6 AND die_3 BETWEEN 1 AND 6 AND "
            "die_4 BETWEEN 1 AND 6 AND die_5 BETWEEN 1 AND 6 AND die_6 BETWEEN 1 AND 6"
            ")",
            name="ck_dice_faces",
        ),
    )

    id = Column(Integer, primary_key=True)
    rules_version = Column(String(16), nullable=False)
    status = Column(String(16), nullable=False)
    opens_at = Column(UTCDateTime, nullable=False)
    locks_at = Column(UTCDateTime, nullable=False)
    generated_at = Column(UTCDateTime, nullable=True)
    settled_at = Column(UTCDateTime, nullable=True)
    die_1 = Column(Integer, nullable=True)
    die_2 = Column(Integer, nullable=True)
    die_3 = Column(Integer, nullable=True)
    die_4 = Column(Integer, nullable=True)
    die_5 = Column(Integer, nullable=True)
    die_6 = Column(Integer, nullable=True)
    dealer_id = Column(String(80), nullable=True)
    # 1 for the single current round. NULL once the round is finished.
    # SQLite and PostgreSQL both allow many NULLs under a unique constraint.
    current_marker = Column(Integer, nullable=True, unique=True)


class Bet(Base):
    __tablename__ = "bets"
    __table_args__ = (
        UniqueConstraint("user_id", "idempotency_key", name="uq_bet_idempotency"),
        UniqueConstraint("user_id", "round_id", "bet_type", name="uq_bet_one_type"),
        CheckConstraint("bet_type IN ('A', 'B', 'C')", name="ck_bet_type"),
        CheckConstraint("status IN ('ACCEPTED', 'SETTLED', 'REFUNDED')", name="ck_bet_status"),
        CheckConstraint("units >= 1", name="ck_bet_units_positive"),
        CheckConstraint("stake_amount >= 1", name="ck_stake_positive"),
        CheckConstraint("gross_payout IS NULL OR gross_payout >= 0", name="ck_gross_nonnegative"),
        CheckConstraint(
            "(magic_number IS NULL OR magic_number BETWEEN 1 AND 6) AND "
            "(supermagic_number IS NULL OR supermagic_number BETWEEN 1 AND 6) AND "
            "(normal_magic_number IS NULL OR normal_magic_number BETWEEN 1 AND 6)",
            name="ck_magic_range",
        ),
        CheckConstraint(
            "supermagic_number IS NULL OR normal_magic_number IS NULL OR supermagic_number != normal_magic_number",
            name="ck_magic_distinct",
        ),
        CheckConstraint(
            "(bet_type = 'A' AND magic_number IS NULL AND supermagic_number IS NULL AND normal_magic_number IS NULL) OR "
            "(bet_type = 'B' AND magic_number IS NOT NULL AND supermagic_number IS NULL AND normal_magic_number IS NULL) OR "
            "(bet_type = 'C' AND magic_number IS NULL AND supermagic_number IS NOT NULL AND normal_magic_number IS NOT NULL)",
            name="ck_magic_by_type",
        ),
    )

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    round_id = Column(Integer, ForeignKey("rounds.id"), nullable=False, index=True)
    bet_type = Column(String(1), nullable=False)
    units = Column(Integer, nullable=False)
    stake_amount = Column(Integer, nullable=False)
    magic_number = Column(Integer, nullable=True)
    supermagic_number = Column(Integer, nullable=True)
    normal_magic_number = Column(Integer, nullable=True)
    rules_version = Column(String(16), nullable=False)
    status = Column(String(16), nullable=False)
    gross_payout = Column(Integer, nullable=True)
    created_at = Column(UTCDateTime, nullable=False)
    settled_at = Column(UTCDateTime, nullable=True)
    idempotency_key = Column(String(80), nullable=False)


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"
    __table_args__ = (
        UniqueConstraint("unique_reference", name="uq_ledger_reference"),
        UniqueConstraint("bet_id", "type", name="uq_ledger_bet_type"),
        CheckConstraint(
            "(type = 'DEMO_GRANT' AND signed_integer_amount > 0 AND bet_id IS NULL AND round_id IS NULL) OR "
            "(type = 'STAKE' AND signed_integer_amount < 0 AND bet_id IS NOT NULL AND round_id IS NOT NULL) OR "
            "(type = 'PAYOUT' AND signed_integer_amount > 0 AND bet_id IS NOT NULL AND round_id IS NOT NULL) OR "
            "(type = 'REFUND' AND signed_integer_amount > 0 AND bet_id IS NOT NULL AND round_id IS NOT NULL)",
            name="ck_ledger_shape",
        ),
    )

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    bet_id = Column(Integer, ForeignKey("bets.id"), nullable=True)
    round_id = Column(Integer, ForeignKey("rounds.id"), nullable=True)
    type = Column(String(16), nullable=False)
    signed_integer_amount = Column(Integer, nullable=False)
    created_at = Column(UTCDateTime, nullable=False)
    unique_reference = Column(String(80), nullable=False)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True)
    actor = Column(String(80), nullable=False)
    action = Column(String(64), nullable=False)
    entity_id = Column(String(64), nullable=False)
    created_at = Column(UTCDateTime, nullable=False)
    metadata_json = Column(Text, nullable=False)
