import base64
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

from fastapi import APIRouter, WebSocket, Depends, WebSocketDisconnect, status
from fastapi.websockets import WebSocketState
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.synthetic_service import (
    set_fake_seed,
    create_batch,
    create_fake_user,
    create_fake_post,
    create_fake_comment,
)
from app.services.synthetic_export_service import export_data
from app.db import get_db_session, User, Post, Comment
from app.services.auth_service import current_active_user, User

router = APIRouter(
    prefix="/ws",
    tags=["Synthetic WebSocket"],
    description="WebSocket para generación y exportación de datos sintéticos en tiempo real. Requiere autenticación.",
)



class WSCommand(BaseModel):
    command: str
    payload: Optional[Dict[str, Any]] = None


@router.on_event("startup")
async def startup_event():
    logger.info("Starting Synthetic WebSocket Service")


@router.websocket("/synthetic")
async def synthetic_websocket(
    websocket: WebSocket,
    db: AsyncSession = Depends(get_db_session),
    user: User = Depends(current_active_user),  # Autenticación obligatoria
):
    await websocket.accept()
    try:
        while True:
            if websocket.client_state != WebSocketState.CONNECTED:
                break

            raw = await websocket.receive_text()
            try:
                msg = WSCommand.model_validate_json(raw)
            except Exception as e:
                await websocket.send_json({"error": f"Invalid command format: {e}"})
                continue

            cmd = msg.command.lower()
            payload = msg.payload or {}

            try:
                if cmd == "set_seed":
                    seed = payload.get("seed")
                    set_fake_seed(seed)
                    await websocket.send_json({"status": "seed_set", "seed": seed})

                elif cmd == "create_batch":
                    batch_id = await create_batch(db, str(user.id))
                    await websocket.send_json({"status": "batch_created", "batch_id": batch_id})

                elif cmd == "create_user":
                    user_data = await create_fake_user(db)
                    await websocket.send_json({"status": "user_created", **user_data})

                elif cmd == "create_post":
                    post = await create_fake_post(db, str(user.id))
                    await websocket.send_json({"status": "post_created", **post})

                elif cmd == "create_comment":
                    post_id = payload["post_id"]
                    comment = await create_fake_comment(db, str(user.id), post_id)
                    await websocket.send_json({"status": "comment_created", **comment})

                elif cmd == "export":
                    entity = payload["entity"]
                    fmt = payload.get("format", "json").lower()

                    # Obtén los datos de la base de datos
                    if entity == "user":
                        result = (await db.execute(select(User))).scalars().all()
                    elif entity == "post":
                        result = (await db.execute(select(Post))).scalars().all()
                    elif entity == "comment":
                        result = (await db.execute(select(Comment))).scalars().all()
                    else:
                        raise ValueError(f"Unsupported entity: {entity}")

                    # Usa export_data para formatear la respuesta
                    export_result = export_data(result, entity, fmt)

                    if fmt == "json" or fmt == "none":
                        # export_data devuelve un dict serializable
                        await websocket.send_json({"status": "export_ready", "entity": entity, "format": fmt, **export_result})
                    elif fmt == "csv" or fmt == "pdf":
                        # export_data devuelve un StreamingResponse, así que extrae el contenido
                        buffer = b"".join([chunk async for chunk in export_result.body_iterator])
                        encoded = base64.b64encode(buffer).decode()
                        filename = f"{entity}s.{fmt}"
                        await websocket.send_json({
                            "status": "export_ready",
                            "entity": entity,
                            "format": fmt,
                            "filename": filename,
                            "data_base64": encoded
                        })
                    else:
                        raise ValueError(f"Unsupported format: {fmt}")

                else:
                    await websocket.send_json({"error": f"Unknown command: {cmd}"})

            except Exception as e:
                logger.error(f"Error handling command {cmd}: {e}")
                await websocket.send_json({"status": "error", "message": str(e)})

    except WebSocketDisconnect:
        logger.info("WebSocket disconnected")

    finally:
        if websocket.client_state == WebSocketState.CONNECTED:
            await websocket.close(code=status.WS_1000_NORMAL_CLOSURE)
