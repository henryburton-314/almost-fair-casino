import asyncio
import contextlib
import logging
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import router
from app.config import Settings
from app.clock import ManualClock, SystemClock
from app.database import init_db, make_engine, make_session_factory
from app.engine.payout import RULES_VERSION
from app.hub import Hub
from app.services.game import Game
from app.ws import ws_router

logger = logging.getLogger(__name__)
BACKEND_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND_ROOT / ".data"
DIST_DIR = BACKEND_ROOT.parent / "frontend" / "dist"


def resolve_secret(settings: Settings) -> str:
    if settings.session_secret:
        return settings.session_secret
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / "session.secret"
    if path.exists():
        existing = path.read_text(encoding="utf-8").strip()
        if existing:
            return existing
    secret = secrets.token_hex(32)
    path.write_text(secret, encoding="utf-8")
    return secret


def resolve_database_url(settings: Settings) -> str:
    if settings.database_url:
        return settings.database_url
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return "sqlite:///" + (DATA_DIR / "casino.db").resolve().as_posix()


class SpaFiles(StaticFiles):
    async def get_response(self, path: str, scope):
        request_path = scope.get("path", "")
        if request_path.startswith("/api") or request_path.startswith("/ws"):
            raise HTTPException(status_code=404)
        try:
            return await super().get_response(path, scope)
        except HTTPException as exc:
            if exc.status_code == 404 and scope.get("method") in ("GET", "HEAD"):
                return await super().get_response("index.html", scope)
            raise


def create_app(settings: Settings | None = None, *, testing: bool = False) -> FastAPI:
    settings = settings or Settings()
    if settings.rules_version != RULES_VERSION:
        raise RuntimeError("This server only implements rules version 1.0.")
    if settings.initial_balance <= 0 or settings.betting_seconds <= 0 or settings.result_seconds < 0:
        raise RuntimeError("Round timing and the opening balance must be positive.")
    if settings.max_units < 1 or settings.max_user_stake_per_round < 1 or settings.max_worst_case_loss < 0:
        raise RuntimeError("Table limits are invalid.")
    if settings.roll_delay_seconds < 0:
        raise RuntimeError("Roll delay cannot be negative.")

    engine = make_engine(resolve_database_url(settings))
    init_db(engine)
    factory = make_session_factory(engine)
    clock = ManualClock() if testing else SystemClock()
    game = Game(
        settings,
        factory,
        clock,
        session_secret=resolve_secret(settings),
        testing=testing,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.game.seed()
        events = app.state.game.recover()
        await app.state.hub.publish_many(events)
        task = None
        if app.state.settings.auto_advance:
            task = asyncio.create_task(round_loop(app))
        try:
            yield
        finally:
            if task is not None:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
            app.state.engine.dispose()

    app = FastAPI(title="Six Dice", lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = factory
    app.state.clock = clock
    app.state.game = game
    app.state.hub = Hub()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:8000",
            "http://localhost:8000",
        ],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    app.include_router(ws_router)
    if DIST_DIR.exists():
        app.mount("/", SpaFiles(directory=DIST_DIR, html=True), name="frontend")
    return app


async def round_loop(app: FastAPI) -> None:
    while True:
        await asyncio.sleep(0.25)
        try:
            events = app.state.game.tick()
        except Exception:
            logger.exception("Round tick failed")
            continue
        try:
            await app.state.hub.publish_many(events)
        except Exception:
            logger.exception("Round broadcast failed")


app = create_app()
