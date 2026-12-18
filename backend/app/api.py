from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse

from app.engine.payout import RULES_VERSION
from app.errors import GameError
from app.schemas import AuthRequest, BetRequest, RefundRequest

router = APIRouter()


def _game(request: Request):
    return request.app.state.game


def _raise(error: GameError) -> None:
    raise HTTPException(status_code=error.status_code, detail=error.message) from error


def current_user(
    request: Request,
    authorization: str | None = Header(default=None),
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required.")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        return _game(request).user_from_token(token)
    except GameError as error:
        _raise(error)


def require_role(user, role: str) -> None:
    if user.role != role:
        raise HTTPException(status_code=403, detail="You do not have access to that action.")


@router.get("/api/health")
def health():
    return {"ok": True, "rules_version": RULES_VERSION}


@router.get("/api/rules")
def rules(request: Request):
    return _game(request).rules_view()


@router.post("/api/auth/register")
def register(body: AuthRequest, request: Request):
    try:
        return _game(request).register(body.username, body.password)
    except GameError as error:
        _raise(error)


@router.post("/api/auth/login")
def login(body: AuthRequest, request: Request):
    try:
        return _game(request).login(body.username, body.password)
    except GameError as error:
        _raise(error)


@router.get("/api/auth/me")
def me(user=Depends(current_user)):
    return {"user": user.public(), "balance": user.balance}


@router.get("/api/me/wallet")
def wallet(user=Depends(current_user)):
    return {"balance": user.balance, "demo_credits": True, "redeemable": False}


@router.get("/api/me/bets")
def my_bets(request: Request, user=Depends(current_user), limit: int = Query(default=50, ge=1, le=100)):
    try:
        return {"bets": _game(request).my_bets(user.id, limit)}
    except GameError as error:
        _raise(error)


@router.get("/api/rounds/current")
def current_round(request: Request):
    try:
        return _game(request).current_round_view()
    except GameError as error:
        _raise(error)


@router.get("/api/rounds/history")
def round_history(request: Request, limit: int = Query(default=20, ge=1, le=50)):
    return {"rounds": _game(request).history(limit)}


@router.get("/api/rounds/{round_id}")
def one_round(round_id: int, request: Request):
    try:
        return _game(request).round_view(round_id)
    except GameError as error:
        _raise(error)


@router.post("/api/bets")
async def place_bet(body: BetRequest, request: Request, user=Depends(current_user)):
    try:
        receipt, events, replay = _game(request).place_bet(user.id, body)
    except GameError as error:
        _raise(error)
    await request.app.state.hub.publish_many(events)
    return JSONResponse(receipt, status_code=200 if replay else 201)


@router.get("/api/dealer/snapshot")
def dealer_snapshot(request: Request, user=Depends(current_user)):
    require_role(user, "dealer")
    try:
        return _game(request).dealer_snapshot()
    except GameError as error:
        _raise(error)


@router.post("/api/dealer/rounds/{round_id}/roll")
async def dealer_roll(round_id: int, request: Request, user=Depends(current_user)):
    require_role(user, "dealer")
    try:
        payload, events = _game(request).roll(round_id, f"user:{user.id}")
    except GameError as error:
        _raise(error)
    await request.app.state.hub.publish_many(events)
    return payload


@router.post("/api/admin/rounds/{round_id}/refund")
async def admin_refund(round_id: int, body: RefundRequest, request: Request, user=Depends(current_user)):
    require_role(user, "admin")
    try:
        payload, events = _game(request).refund(round_id, f"user:{user.id}", body.reason)
    except GameError as error:
        _raise(error)
    await request.app.state.hub.publish_many(events)
    return payload
