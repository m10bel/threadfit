import asyncio
import base64
import logging
from typing import Any, Dict, Optional

import socketio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.socket.auth_socket import verify_cookie_jwt
from app.db import get_db_session, User, Post, Comment
from app.services.synthetic_service import (
    set_fake_seed,
    create_batch,
    create_fake_user,
    create_fake_post,
    create_fake_comment,
)
from app.services.synthetic_export_service import export_data, to_dict_user, to_dict_post, to_dict_comment
from app.services.auth_service import get_user_manager, UserManager
from app.config import settings

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------- #
# Socket.IO server
# --------------------------------------------------------------------------- #
# Puedes ajustar cors_allowed_origins a una lista concreta en producción.
sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins=[str(o) for o in settings.ALLOWED_ORIGINS],  # Antes: "*"
    ping_timeout=30,
    ping_interval=25,
)
socketio_app = socketio.ASGIApp(sio)  # Se montará en /socket.io

# Mantiene el mapping SID -> user_id
_connected_users: Dict[str, str] = {}


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def _safe_sleep(speed: float):
    return max(0.01, 1.0 / speed) if speed else 0.01


async def _acquire_db_session() -> AsyncSession:
    """
    Obtiene una sesión de DB reutilizando el dependency generator.
    """
    gen = get_db_session()
    session = await gen.__anext__()  # Primer yield
    return session


async def _acquire_user_manager() -> UserManager:
    gen = get_user_manager()
    mgr = await gen.__anext__()
    return mgr


def _parse_cookies(environ: Dict[str, Any]) -> Dict[str, str]:
    cookie_header = environ.get("HTTP_COOKIE", "")
    cookies = {}
    if cookie_header:
        for part in cookie_header.split(";"):
            if "=" in part:
                k, v = part.split("=", 1)
                cookies[k.strip()] = v.strip()
    return cookies


async def _emit_error(sid: str, message: str):
    await sio.emit("error", {"status": "error", "message": message}, to=sid)


# --------------------------------------------------------------------------- #
# Conexión / Autenticación
# --------------------------------------------------------------------------- #

@sio.event
async def connect(sid, environ, auth):
    """
    Handshake: verifica el JWT almacenado en cookie 'threadfit_cookie'.
    Si falla, se rechaza la conexión.
    """
    try:
        cookies = _parse_cookies(environ)
        token = cookies.get("threadfit_cookie")
        user_id = verify_cookie_jwt(token)
        if not user_id:
            raise ConnectionRefusedError("unauthorized")
        _connected_users[sid] = str(user_id)
        logger.info(f"Socket.IO connected sid={sid} user_id={user_id}")
    except ConnectionRefusedError:
        raise
    except Exception as exc:
        logger.exception("Error en connect")
        raise ConnectionRefusedError("internal_error") from exc


@sio.event
async def disconnect(sid):
    uid = _connected_users.pop(sid, None)
    logger.info(f"Socket.IO disconnected sid={sid} user_id={uid}")


# --------------------------------------------------------------------------- #
# Echo (similar a echo_socket)
# --------------------------------------------------------------------------- #

@sio.event
async def echo(sid, data):
    """
    Cliente emite:  emit('echo', { message: 'hola' })
    Servidor responde en evento 'echo_response'.
    """
    user_id = _connected_users.get(sid)
    if not user_id:
        return await _emit_error(sid, "Not authenticated")

    msg = (data or {}).get("message")
    await sio.emit("echo_response", {"user_id": user_id, "echo": msg}, to=sid)


# --------------------------------------------------------------------------- #
# Comando genérico (similar al JSON {"command": "...", "payload": {...}})
# Cliente: socket.emit('synthetic_command', { command: 'create_user', payload: {...} })
# --------------------------------------------------------------------------- #

@sio.event
async def synthetic_command(sid, data):
    """
    En lugar de múltiples eventos diferentes, centralizamos la lógica,
    imitando la estructura WSCommand del WebSocket original.
    """
    user_id = _connected_users.get(sid)
    if not user_id:
        return await _emit_error(sid, "Not authenticated")

    if not isinstance(data, dict):
        return await _emit_error(sid, "Invalid payload (expected object)")

    command = (data.get("command") or "").lower()
    payload = data.get("payload") or {}

    # Nuevo session / user_manager por comando (podrías optimizar caching).
    try:
        db: AsyncSession = await _acquire_db_session()
        user_manager: UserManager = await _acquire_user_manager()
    except Exception as exc:
        logger.exception("Dependency acquisition error")
        return await _emit_error(sid, f"Dependency error: {exc}")

    try:
        if command == "create_batch":
            batch_id = await create_batch(db, user_id)
            await db.commit()
            await sio.emit("batch_created", {"status": "batch_created", "batch_id": batch_id}, to=sid)

        elif command == "create_user":
            seed = payload.get("seed")
            set_fake_seed(seed)
            num_users = int(payload.get("num_users", 1))
            speed = float(payload.get("speed_multiplier", 1.0))
            created_users = []
            for i in range(num_users):
                user_obj = await create_fake_user(db, user_manager)
                await db.commit()
                user_data = to_dict_user(user_obj)
                created_users.append(user_data)
                await sio.emit(
                    "progress",
                    {
                        "status": "progress",
                        "type": "user",
                        "current": i + 1,
                        "total": num_users,
                        "user": user_data,
                    },
                    to=sid,
                )
                if i < num_users - 1:
                    await asyncio.sleep(_safe_sleep(speed))
            await sio.emit(
                "user_created",
                {"status": "user_created", "users": created_users},
                to=sid,
            )

        elif command == "create_post":
            seed = payload.get("seed")
            set_fake_seed(seed)
            num_posts = int(payload.get("num_posts", 1))
            speed = float(payload.get("speed_multiplier", 1.0))
            created_posts = []
            for i in range(num_posts):
                post_obj = await create_fake_post(db, user_id)
                await db.commit()
                post_data = to_dict_post(post_obj)
                created_posts.append(post_data)
                await sio.emit(
                    "progress",
                    {
                        "status": "progress",
                        "type": "post",
                        "current": i + 1,
                        "total": num_posts,
                        "post": post_data,
                    },
                    to=sid,
                )
                if i < num_posts - 1:
                    await asyncio.sleep(_safe_sleep(speed))
            await sio.emit(
                "post_created",
                {"status": "post_created", "posts": created_posts},
                to=sid,
            )

        elif command == "create_comment":
            seed = payload.get("seed")
            set_fake_seed(seed)
            post_id = payload.get("post_id")
            if not post_id:
                return await _emit_error(sid, "post_id es requerido")
            num_comments = int(payload.get("num_comments", 1))
            speed = float(payload.get("speed_multiplier", 1.0))
            created_comments = []
            for i in range(num_comments):
                comment_obj = await create_fake_comment(db, user_id, post_id)
                await db.commit()
                comment_data = to_dict_comment(comment_obj)
                created_comments.append(comment_data)
                await sio.emit(
                    "progress",
                    {
                        "status": "progress",
                        "type": "comment",
                        "current": i + 1,
                        "total": num_comments,
                        "comment": comment_data,
                    },
                    to=sid,
                )
                if i < num_comments - 1:
                    await asyncio.sleep(_safe_sleep(speed))
            await sio.emit(
                "comment_created",
                {"status": "comment_created", "comments": created_comments},
                to=sid,
            )

        elif command == "export":
            entity = payload.get("entity")
            fmt = (payload.get("format") or "json").lower()
            entity_map = {
                "user": select(User),
                "post": select(Post),
                "comment": select(Comment),
            }
            if entity not in entity_map:
                raise ValueError(f"Unsupported entity: {entity}")
            stmt = entity_map[entity]
            items = (await db.execute(stmt)).scalars().all()
            export_result = export_data(items, entity, fmt)

            if fmt in {"json", "none"}:
                await sio.emit(
                    "export_ready",
                    {
                        "status": "export_ready",
                        **export_result,
                        "entity": entity,
                        "format": fmt,
                    },
                    to=sid,
                )
            elif fmt in {"csv", "pdf"}:
                buffer = b""
                async for chunk in export_result.body_iterator:
                    if isinstance(chunk, str):
                        chunk = chunk.encode("utf-8")
                    buffer += chunk
                await sio.emit(
                    "export_ready",
                    {
                        "status": "export_ready",
                        "entity": entity,
                        "format": fmt,
                        "filename": f"{entity}s.{fmt}",
                        "data_base64": base64.b64encode(buffer).decode(),
                    },
                    to=sid,
                )
            else:
                raise ValueError(f"Unsupported format: {fmt}")

        else:
            await _emit_error(sid, f"Unknown command: {command}")

    except Exception as exc:
        logger.exception("Command processing error")
        return await _emit_error(sid, "Internal error")
    finally:
        try:
            await db.close()
        except Exception:
            pass


# --------------------------------------------------------------------------- #
# Utilidad para montar en FastAPI (en tu main.py)
# --------------------------------------------------------------------------- #

def mount_socketio(app, path: str = "/socket.io"):
    """
    Monta el endpoint de Socket.IO en la ruta indicada.
    Uso:
        from app.socket.socketio_service import mount_socketio
        mount_socketio(app)
    """
    app.mount(path, socketio_app)
    logger.info(f"Socket.IO mounted at {path}")
    return sio