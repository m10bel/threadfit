from fastapi import APIRouter, Depends, Query
import asyncio

from app.routes.schemas import CommentRequest, PostRequest, UserRequest
from app.services.auth_service import current_active_user, get_token_from_cookie, get_user_manager
from app.db import User, get_db_session
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import logger
from app.services.synthetic_service import (
    create_batch,
    create_fake_user,
    create_fake_post,
    create_fake_comment,
    set_fake_seed,
)
from app.services.synthetic_export_service import export_data
from sqlalchemy.exc import IntegrityError

# Router dedicado a generación de datos sintéticos
synthetic_router = APIRouter(prefix="/synthetic", tags=["Synthetic Data Generation"])

def _safe_sleep(speed: float):
    """Calcula un sleep mínimo para no saturar el event loop.
    speed representa cuántos elementos por segundo se desean (aprox).
    Retorna un valor mínimo de 0.01s para evitar bucles ajustados."""
    return max(0.01, 1.0 / speed)

@synthetic_router.post("/users", summary="Generar y registrar usuarios ficticios")
async def generate_users(
    request: UserRequest,
    format: str = Query("json", enum=["json", "csv", "pdf", "none"]),
    token: str = Depends(get_token_from_cookie),          # Se obtiene el token desde la cookie
    current_user: User = Depends(current_active_user),    # Verifica usuario autenticado y activo
    db: AsyncSession = Depends(get_db_session),           # Sesión async de Base de Datos
    user_manager = Depends(get_user_manager),             # Gestor de creación de usuarios (fastapi-users)
):
    # Semilla opcional para reproducibilidad
    set_fake_seed(request.seed)
    if request.seed is not None:
        logger.info(f"Semilla establecida para Faker: {request.seed}")

    # Crea un batch para agrupar esta generación (trazabilidad)
    batch_id = await create_batch(db, current_user.id)
    logger.info(f"Batch creado y guardado en la base de datos: {batch_id}")

    generated_users = []
    # Genera usuarios uno a uno para permitir streaming futuro o control de velocidad
    for _ in range(request.num_users):
        user_data = await create_fake_user(db, user_manager=user_manager)
        generated_users.append(user_data)
        # Control de velocidad (simulación más realista)
        await asyncio.sleep(_safe_sleep(request.speed_multiplier))
    logger.info(f"Generación de usuarios completada. Total: {len(generated_users)}")

    # Exporta en el formato solicitado (json / csv / pdf / none)
    return export_data(generated_users, "user", format)

@synthetic_router.post("/posts", summary="Generar y registrar publicaciones ficticias")
async def generate_posts(
    request: PostRequest,
    format: str = Query("json", enum=["json", "csv", "pdf", "none"]),
    token: str = Depends(get_token_from_cookie),
    current_user: User = Depends(current_active_user),
    db: AsyncSession = Depends(get_db_session),
):
    set_fake_seed(request.seed)
    if request.seed is not None:
        logger.info(f"Semilla establecida para Faker: {request.seed}")

    batch_id = await create_batch(db, current_user.id)
    logger.info(f"Batch creado y guardado en la base de datos: {batch_id}")

    generated_posts = []
    for _ in range(request.num_posts):
        try:
            # Se asume que request.user_id es el autor del post
            post_data = await create_fake_post(db, request.user_id)
        except IntegrityError as e:
            # Si falla por FK inexistente, devolver error claro al cliente
            await db.rollback()
            if "foreign key constraint" in str(e).lower() or "violates foreign key" in str(e).lower():
                from fastapi import HTTPException
                raise HTTPException(
                    status_code=400,
                    detail=f"El user_id '{request.user_id}' no existe."
                )
            # Relevanta excepciones no controladas
            raise
        generated_posts.append(post_data)
        await asyncio.sleep(_safe_sleep(request.speed_multiplier))
    logger.info(f"Generación de publicaciones completada. Total: {len(generated_posts)}")
    return export_data(generated_posts, "post", format)

@synthetic_router.post("/comments", summary="Generar y registrar comentarios ficticios")
async def generate_comments(
    request: CommentRequest,
    format: str = Query("json", enum=["json", "csv", "pdf", "none"]),
    token: str = Depends(get_token_from_cookie),
    current_user: User = Depends(current_active_user),
    db: AsyncSession = Depends(get_db_session),
):
    set_fake_seed(request.seed)
    if request.seed is not None:
        logger.info(f"Semilla establecida para Faker: {request.seed}")

    batch_id = await create_batch(db, current_user.id)
    logger.info(f"Batch creado y guardado en la base de datos: {batch_id}")

    generated_comments = []
    for _ in range(request.num_comments):
        # El autor del comentario se fija como el usuario autenticado (current_user.id)
        comment_data = await create_fake_comment(db, current_user.id, request.post_id)
        generated_comments.append(comment_data)
        await asyncio.sleep(_safe_sleep(request.speed_multiplier))
    logger.info(f"Generación de comentarios completada. Total: {len(generated_comments)}")
    return export_data(generated_comments, "comment", format)
