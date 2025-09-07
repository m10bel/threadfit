from math import ceil
import uuid
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db_session, User, Post
from app.services.auth_service import current_active_user

from .schemas import PaginatedPostsResponse, UserRead

# Router para operaciones del perfil del usuario autenticado.
# Se añade dependencia global para requerir autenticación en todos los endpoints.
profile_router = APIRouter(
    prefix="/user",
    tags=["Profile Settings"],
    dependencies=[Depends(current_active_user)]
)

@profile_router.get(
    "/profile",
    response_model=UserRead,
    summary="Obtener perfil del usuario autenticado",
)
async def profile(user: User = Depends(current_active_user)):
    """
    Retorna los datos básicos del usuario autenticado.
    """
    return user  # FastAPI lo serializa según el esquema UserRead

@profile_router.get(
    "/{user_id}/posts",
    response_model=PaginatedPostsResponse,
    summary="Listar posts del usuario autenticado",
)
async def get_user_posts(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(current_active_user),
    page: int = Query(1, ge=1),
    per_page: int = Query(10, ge=1, le=100),
):
    """
    Lista los posts del usuario autenticado (no permite ver los de otros).
    Aplica paginación simple con limit/offset.
    """
    # Autorización: solo el dueño puede consultar sus posts
    if current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acceso no autorizado",
        )

    # Total de posts del usuario (para paginación)
    total_q = await db.execute(
        select(func.count()).select_from(Post).where(Post.user_id == user_id)
    )
    total = total_q.scalar_one()

    # Consulta paginada de posts (orden inverso por creación)
    stmt = (
        select(Post)
        .where(Post.user_id == user_id)
        .order_by(Post.created_at.desc())
        .limit(per_page)
        .offset((page - 1) * per_page)
    )
    result = await db.execute(stmt)
    posts = result.scalars().all()

    # Cálculo de páginas totales
    pages = ceil(total / per_page) if per_page else 1

    # Estructura de respuesta normalizada
    return PaginatedPostsResponse(
        posts=posts,
        total=total,
        pages=pages,
        current_page=page,
        per_page=per_page,
        has_next=(page * per_page) < total,
        has_prev=page > 1,
    )
