import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from flask import current_app
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from config import Config
from ..extensions import db
from ..models.wallet import UserWallet, WalletReservation, WalletLedger
from ..models.workflow import WorkflowOperation


class BillingConfigError(RuntimeError):
    error_key = "billing.notConfigured"


class InsufficientCoinsError(RuntimeError):
    error_key = "billing.insufficientCoins"

    def __init__(self, required_coins: int, balance_coins: int):
        super().__init__("Insufficient coins for job search")
        self.required_coins = required_coins
        self.balance_coins = balance_coins


class PriceChangedError(RuntimeError):
    error_key = "billing.priceChanged"

    def __init__(self, billing_info: dict):
        super().__init__("Job search price has changed; please confirm the updated price")
        self.billing_info = billing_info


class InsufficientWalletBalanceError(RuntimeError):
    error_key = "admin.insufficientWalletBalance"

    def __init__(self, balance_coins: int, requested_delta: int):
        super().__init__("Wallet balance is insufficient for requested debit")
        self.balance_coins = balance_coins
        self.requested_delta = requested_delta


def _cfg(key: str, default=None):
    try:
        if key in current_app.config:
            return current_app.config[key]
    except RuntimeError:
        pass
    return getattr(Config, key, default)


def make_price_token(price_version: str, cost_coins: int) -> str:
    secret = str(_cfg("SECRET_KEY", "dev-secret-key")).encode("utf-8")
    msg = f"{price_version}:{cost_coins}".encode("utf-8")
    digest = hmac.new(secret, msg, hashlib.sha256).hexdigest()[:24]
    return f"{price_version}.{cost_coins}.{digest}"


def get_job_search_billing_info() -> dict:
    """
    Resolve explicit billing configuration for job search.
    - BILLING_MODE == 'disabled' -> free dev/test mode
    - BILLING_MODE == 'enabled' and JOB_SEARCH_COST_COINS > 0 -> paid mode with price_token
    - Otherwise -> raises BillingConfigError
    """
    mode = (_cfg("BILLING_MODE", "") or "").strip().lower()
    if mode == "disabled":
        return {
            "enabled": False,
            "cost_coins": 0,
            "mode": "disabled",
            "message": "Job search billing is explicitly disabled (free mode).",
        }

    if mode == "enabled":
        cost = _cfg("JOB_SEARCH_COST_COINS", None)
        if not isinstance(cost, int) or cost <= 0:
            raise BillingConfigError(
                "Billing is enabled, but JOB_SEARCH_COST_COINS is not configured to a positive integer."
            )
        price_version = str(_cfg("BILLING_PRICE_VERSION", "v1") or "v1")
        return {
            "enabled": True,
            "cost_coins": cost,
            "price_version": price_version,
            "price_token": make_price_token(price_version, cost),
            "mode": "enabled",
        }

    raise BillingConfigError(
        "BILLING_MODE must be explicitly configured as 'enabled' or 'disabled'."
    )


def verify_price_confirmation(billing_info: dict, client_price_token: str | None):
    if not billing_info.get("enabled"):
        return
    expected = billing_info.get("price_token")
    if not client_price_token or not hmac.compare_digest(str(client_price_token), str(expected)):
        raise PriceChangedError(billing_info)


def get_wallet_balance(user_id: int) -> int:
    wallet = db.session.get(UserWallet, user_id)
    return wallet.balance if wallet else 0


def credit_wallet_for_fixture(user_id: int, amount: int, reason: str = "test_fixture") -> int:
    """Internal/test helper only (never exposed as a public HTTP endpoint)."""
    if amount <= 0:
        raise ValueError("Credit amount must be positive")
    wallet = db.session.get(UserWallet, user_id)
    if not wallet:
        wallet = UserWallet(user_id=user_id, balance=0, version=1)
        db.session.add(wallet)
        db.session.flush()
    wallet.balance += amount
    wallet.version += 1
    wallet.updated_at = datetime.now(timezone.utc)
    db.session.add(
        WalletLedger(
            user_id=user_id,
            event_type="credit",
            amount_delta=amount,
            balance_after=wallet.balance,
            metadata_json={"reason": reason},
        )
    )
    db.session.commit()
    return wallet.balance


def admin_adjust_wallet(
    *,
    user_id: int,
    amount_delta: int,
    reason: str,
    admin_user_id: int,
) -> dict:
    """
    Adjust a user's coin balance from the admin panel and record an immutable WalletLedger entry.
    Supports both positive credits and negative debits (without allowing balance < 0).
    """
    if not isinstance(amount_delta, int) or isinstance(amount_delta, bool) or amount_delta == 0:
        raise ValueError("amount_delta must be a non-zero integer")

    now = datetime.now(timezone.utc)
    wallet = db.session.get(UserWallet, user_id)

    if amount_delta < 0:
        if not wallet or wallet.balance < abs(amount_delta):
            current_bal = wallet.balance if wallet else 0
            raise InsufficientWalletBalanceError(current_bal, amount_delta)
        result = db.session.execute(
            text(
                "UPDATE user_wallets "
                "SET balance = balance + :delta, version = version + 1, updated_at = :now "
                "WHERE user_id = :uid AND balance >= :required"
            ),
            {
                "delta": amount_delta,
                "now": now,
                "uid": user_id,
                "required": abs(amount_delta),
            },
        )
        if result.rowcount == 0:
            db.session.rollback()
            raise InsufficientWalletBalanceError(get_wallet_balance(user_id), amount_delta)
        db.session.expire(wallet)
        wallet = db.session.get(UserWallet, user_id)
        event_type = "admin_debit"
    else:
        if not wallet:
            wallet = UserWallet(user_id=user_id, balance=0, version=1, updated_at=now)
            db.session.add(wallet)
            db.session.flush()
        wallet.balance += amount_delta
        wallet.version += 1
        wallet.updated_at = now
        event_type = "admin_credit"

    ledger = WalletLedger(
        user_id=user_id,
        event_type=event_type,
        amount_delta=amount_delta,
        balance_after=wallet.balance,
        metadata_json={
            "reason": (reason or "admin_adjustment")[:300],
            "admin_user_id": admin_user_id,
        },
        created_at=now,
    )
    db.session.add(ledger)
    db.session.commit()

    return {
        "user_id": user_id,
        "balance": wallet.balance,
        "delta": amount_delta,
        "event_type": event_type,
        "ledger_id": ledger.ledger_id,
    }


def reserve_coins(
    *,
    user_id: int,
    chat_id: int,
    operation_id: int | None,
    idempotency_key: str,
    amount: int,
) -> WalletReservation:
    """
    Atomically reserve coins using a conditional UPDATE (no lock held across
    external LLM/embedding calls). Prevents negative balances under concurrent requests.
    """
    if amount <= 0:
        raise ValueError("Reservation amount must be positive")

    # Reconcile expired reservations for this user first so stranded holds don't block them.
    reconcile_expired_reservations(user_id=user_id)

    # Check if reservation for this (user_id, idempotency_key) already exists
    existing = WalletReservation.query.filter_by(
        user_id=user_id, idempotency_key=idempotency_key
    ).first()
    if existing:
        return existing

    # Ensure wallet row exists (default 0 balance)
    wallet = db.session.get(UserWallet, user_id)
    if not wallet:
        raise InsufficientCoinsError(required_coins=amount, balance_coins=0)

    now = datetime.now(timezone.utc)
    ttl_seconds = int(_cfg("RESERVATION_TTL_SECONDS", 300))
    expires_at = now + timedelta(seconds=ttl_seconds)

    # Atomic conditional debit: only succeeds if balance >= amount
    result = db.session.execute(
        text(
            "UPDATE user_wallets "
            "SET balance = balance - :amt, version = version + 1, updated_at = :now "
            "WHERE user_id = :uid AND balance >= :amt"
        ),
        {"amt": amount, "uid": user_id, "now": now},
    )

    if result.rowcount == 0:
        db.session.rollback()
        current_bal = get_wallet_balance(user_id)
        raise InsufficientCoinsError(required_coins=amount, balance_coins=current_bal)

    db.session.expire(wallet)
    refreshed = db.session.get(UserWallet, user_id)
    balance_after = refreshed.balance if refreshed else 0

    reservation = WalletReservation(
        user_id=user_id,
        chat_id=chat_id,
        operation_id=operation_id,
        idempotency_key=idempotency_key,
        amount=amount,
        status="reserved",
        expires_at=expires_at,
    )
    db.session.add(reservation)
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        existing = WalletReservation.query.filter_by(
            user_id=user_id, idempotency_key=idempotency_key
        ).first()
        if existing:
            return existing
        raise

    db.session.add(
        WalletLedger(
            user_id=user_id,
            reservation_id=reservation.reservation_id,
            event_type="reserve",
            amount_delta=-amount,
            balance_after=balance_after,
            metadata_json={"chat_id": chat_id, "operation_id": operation_id},
        )
    )
    db.session.commit()
    return reservation


def capture_reservation(reservation_id: int, commit: bool = False) -> bool:
    """
    Finalize a coin reservation in the SAME transaction as durable result commit.
    Uses a state-checked conditional UPDATE to avoid races with release/expiry.
    """
    now = datetime.now(timezone.utc)
    result = db.session.execute(
        text(
            "UPDATE wallet_reservations "
            "SET status = 'captured', finalized_at = :now "
            "WHERE reservation_id = :rid AND status = 'reserved'"
        ),
        {"rid": reservation_id, "now": now},
    )
    if result.rowcount == 0:
        return False

    res = db.session.get(WalletReservation, reservation_id)
    if res:
        db.session.expire(res)
        res = db.session.get(WalletReservation, reservation_id)
        bal = get_wallet_balance(res.user_id)
        db.session.add(
            WalletLedger(
                user_id=res.user_id,
                reservation_id=res.reservation_id,
                event_type="capture",
                amount_delta=0,
                balance_after=bal,
                metadata_json={"chat_id": res.chat_id, "operation_id": res.operation_id},
            )
        )
    if commit:
        db.session.commit()
    return True


def release_reservation(
    reservation_id: int,
    *,
    reason: str = "failed",
    expired: bool = False,
    commit: bool = True,
) -> bool:
    """
    Atomically release a reserved hold and refund coins to UserWallet.
    Safe to call multiple times (idempotent via status='reserved' guard).
    """
    now = datetime.now(timezone.utc)
    target_status = "expired" if expired else "released"
    result = db.session.execute(
        text(
            "UPDATE wallet_reservations "
            "SET status = :target_status, finalized_at = :now "
            "WHERE reservation_id = :rid AND status = 'reserved'"
        ),
        {"rid": reservation_id, "target_status": target_status, "now": now},
    )
    if result.rowcount == 0:
        return False

    res = db.session.get(WalletReservation, reservation_id)
    if not res:
        return False
    db.session.expire(res)
    res = db.session.get(WalletReservation, reservation_id)

    db.session.execute(
        text(
            "UPDATE user_wallets "
            "SET balance = balance + :amt, version = version + 1, updated_at = :now "
            "WHERE user_id = :uid"
        ),
        {"amt": res.amount, "uid": res.user_id, "now": now},
    )
    wallet = db.session.get(UserWallet, res.user_id)
    if wallet:
        db.session.expire(wallet)
        wallet = db.session.get(UserWallet, res.user_id)
    balance_after = wallet.balance if wallet else res.amount

    db.session.add(
        WalletLedger(
            user_id=res.user_id,
            reservation_id=res.reservation_id,
            event_type="expire" if expired else "release",
            amount_delta=res.amount,
            balance_after=balance_after,
            metadata_json={"reason": reason, "chat_id": res.chat_id},
        )
    )
    if commit:
        db.session.commit()
    return True


def reconcile_expired_reservations(user_id: int | None = None) -> int:
    """Release reservations stranded past expires_at and mark stale ops failed."""
    now = datetime.now(timezone.utc)
    query = WalletReservation.query.filter(
        WalletReservation.status == "reserved",
        WalletReservation.expires_at <= now,
    )
    if user_id is not None:
        query = query.filter(WalletReservation.user_id == user_id)

    expired_rows = query.all()
    count = 0
    for row in expired_rows:
        if release_reservation(row.reservation_id, reason="expired_reconciliation", expired=True, commit=False):
            count += 1
            if row.operation_id:
                op = db.session.get(WorkflowOperation, row.operation_id)
                if op and op.status == "processing":
                    op.status = "failed"
                    op.error_code = "billing.reservationExpired"
                    op.error_message = "Operation expired before completion; reservation released."
                    op.finished_at = now
    if count:
        db.session.commit()
    return count
