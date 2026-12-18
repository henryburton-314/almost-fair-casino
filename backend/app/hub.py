class Hub:
    """Public table events, plus per-user wallet and bet messages."""

    def __init__(self) -> None:
        self._public: set = set()
        self._users: dict[int, set] = {}

    def connect(self, websocket, user_id: int | None) -> None:
        self._public.add(websocket)
        if user_id is not None:
            self._users.setdefault(user_id, set()).add(websocket)

    def disconnect(self, websocket, user_id: int | None) -> None:
        self._public.discard(websocket)
        if user_id is not None and user_id in self._users:
            self._users[user_id].discard(websocket)
            if not self._users[user_id]:
                del self._users[user_id]

    async def publish_many(self, events: list[dict]) -> None:
        for event in events:
            await self.publish(event)

    async def publish(self, event: dict) -> None:
        if event.get("audience") == "user":
            targets = list(self._users.get(event["user_id"], ()))
        else:
            targets = list(self._public)
        dead = []
        for websocket in targets:
            try:
                await websocket.send_json(event["payload"])
            except Exception:
                dead.append(websocket)
        for websocket in dead:
            self._public.discard(websocket)
            for sockets in self._users.values():
                sockets.discard(websocket)
