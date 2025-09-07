# ws.py  ─── FastAPI 0.111 / Pydantic 2
import base64
import logging
import asyncio
from typing import Any, Dict, Optional

from fastapi import (
    APIRouter, WebSocket, Depends,
    WebSocketException, WebSocketDisconnect, status
)
from fastapi.websockets import WebSocketState
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.socket.auth_socket import verify_cookie_jwt     
from app.db import get_db_session, User, Post, Comment
from app.services.synthetic_service import (
    set_fake_seed, create_batch,
    create_fake_user, create_fake_post, create_fake_comment
)
from app.services.synthetic_export_service import export_data
from app.services.auth_service import UserManager, get_user_manager

logger = logging.getLogger(__name__)

# Socket.IO Explotar esta parte y seguridad más

router = APIRouter(
    prefix="/ws",                # la URL final será /ws/...  (¡antes era /ws/ws!)
    tags=["Synthetic WebSocket"]
)

# --------------------------------------------------------------------------- #
# Pydantic helper
# --------------------------------------------------------------------------- #

class WSCommand(BaseModel):
    command: str
    payload: Optional[Dict[str, Any]] = None

# --------------------------------------------------------------------------- #
# WebSocket autenticado por COOKIE
# --------------------------------------------------------------------------- #

@router.websocket("/")
async def echo_socket(ws: WebSocket):
    """
    Socket de ‘eco’ protegido por un JWT guardado en cookie: `threadfit_cookie`.
    """
    token = ws.cookies.get("threadfit_cookie")
    user_id: Optional[str] = verify_cookie_jwt(token)

    if not user_id:
        # 1008 - Policy Violation
        raise WebSocketException(code=status.WS_1008_POLICY_VIOLATION)

    await ws.accept()

    try:
        while True:
            msg = await ws.receive_text()
            await ws.send_text(f"[{user_id}] → {msg}")
    except WebSocketDisconnect:
        logger.info("Echo socket disconnected")

# --------------------------------------------------------------------------- #
# WebSocket de “datos sintéticos”
# – Acepta JWT en cookie (preferido) **o** en query (?token=...)
#   para facilitar uso desde cURL / testers
# --------------------------------------------------------------------------- #

def _safe_sleep(speed: float):
    """Evita sleeps demasiado pequeños."""
    return max(0.01, 1.0 / speed) if speed else 0.01

@router.websocket("/synthetic")
async def synthetic_socket(
    ws: WebSocket,
    db: AsyncSession = Depends(get_db_session),
    user_manager: UserManager = Depends(get_user_manager),
):
    # 1️⃣ Autenticación --------------------------------------------------------

    token = ws.cookies.get("threadfit_cookie")
    user_id: Optional[str] = verify_cookie_jwt(token)

    if not user_id:
        # 1008 - Policy Violation
        raise WebSocketException(code=status.WS_1008_POLICY_VIOLATION)

    await ws.accept()

    # 2️⃣ Loop principal -------------------------------------------------------

    try:
        while True:
            if ws.client_state != WebSocketState.CONNECTED:
                break

            raw = await ws.receive_text()

            # ----- Parseo seguro con Pydantic --------------------------------
            try:
                cmd_msg = WSCommand.model_validate_json(raw)
            except ValidationError as exc:
                await ws.send_json({"error": f"Invalid command: {exc}"})
                continue

            cmd = cmd_msg.command.lower()
            payload = cmd_msg.payload or {}

            try:
                # ----------------- Comandos soportados -----------------------
                if cmd == "create_batch":
                    batch_id = await create_batch(db, str(user_id))
                    await db.commit()
                    await ws.send_json({"status": "batch_created",
                                        "batch_id": batch_id})

                elif cmd == "create_user":
                    seed = payload.get("seed")
                    set_fake_seed(seed)
                    num_users = payload.get("num_users", 1)
                    speed = payload.get("speed_multiplier", 1.0)
                    created_users = []
                    for i in range(num_users):
                        user_obj = await create_fake_user(db, user_manager)
                        await db.commit()
                        from app.services.synthetic_export_service import to_dict_user
                        user_data = to_dict_user(user_obj)
                        created_users.append(user_data)
                        await ws.send_json({
                            "status": "progress",
                            "type": "user",
                            "current": i + 1,
                            "total": num_users,
                            "user": user_data,
                        })
                        if i < num_users - 1:
                            await asyncio.sleep(_safe_sleep(speed))
                    await ws.send_json({"status": "user_created", "users": created_users})

                elif cmd == "create_post":
                    seed = payload.get("seed")
                    set_fake_seed(seed)
                    num_posts = payload.get("num_posts", 1)
                    speed = payload.get("speed_multiplier", 1.0)
                    created_posts = []
                    for i in range(num_posts):
                        post_obj = await create_fake_post(db, str(user_id))
                        await db.commit()
                        from app.services.synthetic_export_service import to_dict_post
                        post_data = to_dict_post(post_obj)
                        created_posts.append(post_data)
                        await ws.send_json({
                            "status": "progress",
                            "type": "post",
                            "current": i + 1,
                            "total": num_posts,
                            "post": post_data,
                        })
                        if i < num_posts - 1:
                            await asyncio.sleep(_safe_sleep(speed))
                    await ws.send_json({"status": "post_created", "posts": created_posts})

                elif cmd == "create_comment":
                    seed = payload.get("seed")
                    set_fake_seed(seed)
                    post_id = payload.get("post_id")
                    num_comments = payload.get("num_comments", 1)
                    speed = payload.get("speed_multiplier", 1.0)
                    if not post_id:
                        await ws.send_json({"status": "error", "message": "post_id es requerido para crear un comentario"})
                        continue
                    created_comments = []
                    for i in range(num_comments):
                        comment_obj = await create_fake_comment(db, str(user_id), post_id)
                        await db.commit()
                        from app.services.synthetic_export_service import to_dict_comment
                        comment_data = to_dict_comment(comment_obj)
                        created_comments.append(comment_data)
                        await ws.send_json({
                            "status": "progress",
                            "type": "comment",
                            "current": i + 1,
                            "total": num_comments,
                            "comment": comment_data,
                        })
                        if i < num_comments - 1:
                            await asyncio.sleep(_safe_sleep(speed))
                    await ws.send_json({"status": "comment_created", "comments": created_comments})

                elif cmd == "export":
                    entity = payload.get("entity")
                    fmt    = (payload.get("format") or "json").lower()

                    entity_map = {"user": select(User), "post": select(Post), "comment": select(Comment)}
                    if entity not in entity_map:
                        raise ValueError(f"Unsupported entity: {entity}")
                    stmt = entity_map[entity]

                    items = (await db.execute(stmt)).scalars().all()
                    export_result = export_data(items, entity, fmt)

                    if fmt in {"json", "none"}:
                        await ws.send_json({"status": "export_ready", **export_result, "entity": entity, "format": fmt})
                    elif fmt in {"csv", "pdf"}:
                        buffer = b""
                        async for chunk in export_result.body_iterator:
                            if isinstance(chunk, str):
                                chunk = chunk.encode("utf-8")
                            buffer += chunk
                        await ws.send_json({
                            "status": "export_ready",
                            "entity": entity,
                            "format": fmt,
                            "filename": f"{entity}s.{fmt}",
                            "data_base64": base64.b64encode(buffer).decode(),
                        })
                    else:
                        raise ValueError(f"Unsupported format: {fmt}")
                else:
                    await ws.send_json({"error": f"Unknown command: {cmd}"})

            # ---------------------- Gestión de errores ------------------------
            except Exception as exc:
                logger.exception("Command error")
                await ws.send_json({"status": "error", "message": str(exc)})

    except WebSocketDisconnect:
        logger.info("Synthetic socket disconnected")

    finally:
        if ws.client_state == WebSocketState.CONNECTED:
            await ws.close(code=status.WS_1000_NORMAL_CLOSURE)
