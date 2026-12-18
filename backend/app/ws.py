from fastapi import APIRouter, WebSocket, WebSocketDisconnect

ws_router = APIRouter()


@ws_router.websocket("/ws/table")
async def table_socket(websocket: WebSocket):
    await websocket.accept()
    game = websocket.app.state.game
    hub = websocket.app.state.hub
    token = websocket.query_params.get("token")
    user_id = None
    if token:
        try:
            user_id = game.user_from_token(token).id
        except Exception:
            user_id = None
    hub.connect(websocket, user_id)
    try:
        for payload in game.connection_snapshot(user_id):
            await websocket.send_json(payload)
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        hub.disconnect(websocket, user_id)
