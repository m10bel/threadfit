from math import ceil
import uuid
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import logger
from app.db import get_db_session, Post, User
from app.services.auth_service import current_active_user

from .schemas import (
    PostCreate,
    PostOut,
    PaginatedPostsResponse,
    MessageResponse,
)

# Router principal para operaciones sobre publicaciones (posts)
posts_router = APIRouter(
    prefix="/posts", 
    tags=["Posts Settings"]  # Etiqueta usada en la documentación Swagger
)

@posts_router.get(
    "/all_posts",
    response_model=PaginatedPostsResponse,
    summary="Listar todas las publicaciones paginadas",
)
async def get_all_posts(
    page: int = Query(1, ge=1),              # Página solicitada (>=1)
    per_page: int = Query(10, ge=1, le=100), # Tamaño de página (1..100)
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedPostsResponse:
    """
    Devuelve todas las publicaciones con paginación.
    Incluye relaciones: usuario y comentarios (lazy optimized con selectinload).
    """
    logger.info(f"Solicitud para listar publicaciones: page={page}, per_page={per_page}")

    # 1. Obtener total de registros (para calcular páginas)
    total_stmt = select(func.count()).select_from(Post)
    total_result = await db.execute(total_stmt)
    total = total_result.scalar_one()
    logger.info(f"Total de publicaciones: {total}")

    # 2. Query principal con carga anticipada de relaciones
    stmt = (
        select(Post)
        .options(
            selectinload(Post.comments),  # Carga comentarios en lote
            selectinload(Post.user),      # Carga autor del post
        )
        .offset((page - 1) * per_page)    # Desplazamiento
        .limit(per_page)                  # Límite por página
    )
    result = await db.execute(stmt)
    posts = result.scalars().all()
    logger.info(f"Publicaciones obtenidas: {len(posts)}")

    # 3. Cálculo de páginas totales (ceil evita truncar)
    pages = ceil(total / per_page) if per_page else 1

    # 4. Respuesta estructurada
    return PaginatedPostsResponse(
        posts=posts,
        total=total,
        pages=pages,
        current_page=page,
        per_page=per_page,
        has_next=(page * per_page) < total,
        has_prev=page > 1,
    )

@posts_router.post(
    "/create_post",
    response_model=MessageResponse[PostOut],
    status_code=status.HTTP_201_CREATED,
    summary="Crear una nueva publicación",
    dependencies=[Depends(current_active_user)],  # Asegura autenticación previa
)
async def create_post(
    payload: PostCreate,
    db: AsyncSession = Depends(get_db_session),
    user: User = Depends(current_active_user),
):
    """
    Crea una nueva publicación asociada al usuario autenticado.
    """
    # Instancia del modelo (no persistido aún)
    new_post = Post(
        title=payload.title,
        content=payload.content,
        is_published=payload.is_published,
        user_id=user.id,
    )
    try:
        db.add(new_post)
        await db.commit()        # Persiste en BD
        await db.refresh(new_post)  # Recupera valores generados (id, timestamps)
    except Exception as e:
        logger.exception("Error al crear la publicación")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al crear la publicación: {e}"
        )
    return MessageResponse(msg="Publicación creada con éxito.", data=new_post)

@posts_router.delete(
    "/{post_id}",
    response_model=MessageResponse[None],
    status_code=status.HTTP_200_OK,
    summary="Eliminar una publicación",
    dependencies=[Depends(current_active_user)],
)
async def delete_post(
    post_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
    user: User = Depends(current_active_user),
):
    """
    Elimina una publicación solo si pertenece al usuario autenticado.
    """
    # Verificación de existencia y propiedad
    post = await db.get(Post, post_id)
    if not post or post.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Publicación no encontrada o no autorizada."
        )
    try:
        await db.delete(post)
        await db.commit()
    except Exception as e:
        logger.exception("Error al eliminar la publicación")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al eliminar la publicación."
        )
    return MessageResponse(msg="Publicación eliminada con éxito.", data=None)
