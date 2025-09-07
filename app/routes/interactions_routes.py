import uuid
from typing import List
from sqlalchemy import select

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.db import get_db_session, Post, Comment, Like, User
from app.services.auth_service import current_active_user
from .schemas import (
    CommentCreate,
    CommentOut,
    MessageResponse,
)

# Router para endpoints de interacción (likes y comentarios)
interactions_router = APIRouter(
    prefix="/interactions",
    tags=["Likes & Comments"]
)

@interactions_router.get(
    "/{post_id}/comments",
    response_model=List[CommentOut],
    summary="Listar comentarios de una publicación",
)
async def get_comments(
    post_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> List[CommentOut]:
    """
    Devuelve los comentarios de una publicación específica.
    Si no hay comentarios, retorna una lista vacía.
    """
    # Consulta filtrando por post_id
    result = await db.execute(select(Comment).where(Comment.post_id == post_id))
    comments = result.scalars().all()
    return comments

@interactions_router.post(
    "/{post_id}/comments",
    response_model=MessageResponse[CommentOut],
    status_code=status.HTTP_201_CREATED,
    summary="Publicar un comentario en una publicación",
    dependencies=[Depends(current_active_user)]  # Fuerza auth antes de entrar
)
async def post_comment(
    post_id: uuid.UUID,
    comment_data: CommentCreate,
    db: AsyncSession = Depends(get_db_session),
    user: User = Depends(current_active_user),  # Usuario autenticado
):
    """
    Crea un nuevo comentario en el post indicado.
    El autor se toma del usuario autenticado.
    """
    # Validar existencia del post (evita FK fallida más tarde)
    post = await db.get(Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Publicación no encontrada.")

    # Instancia en memoria sin flush todavía
    new_comment = Comment(
        post_id=post_id,
        user_id=user.id,
        content=comment_data.content,
    )
    db.add(new_comment)
    try:
        await db.commit()          # Persiste
        await db.refresh(new_comment)  # Obtiene valores generados (id, timestamps)
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=500, detail=f"Error al publicar el comentario: {e}"
        )
    return MessageResponse(
        msg="Comentario publicado con éxito.",
        data=new_comment,
    )

@interactions_router.post(
    "/{post_id}/like",
    response_model=MessageResponse[None],
    summary="Dar like a una publicación",
    dependencies=[Depends(current_active_user)]
)
async def like_post(
    post_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
    user: User = Depends(current_active_user),
):
    """
    Crea un like asociado al usuario autenticado para el post dado.
    Evita duplicados verificando existencia previa.
    """
    # Verificar post
    post = await db.get(Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Publicación no encontrada.")

    # Verificar like duplicado (clave compuesta lógica user_id + post_id)
    existing_like = await db.execute(
        select(Like).where(Like.post_id == post_id, Like.user_id == user.id)
    )
    if existing_like.scalar_one_or_none():
        raise HTTPException(
            status_code=400, detail="Ya has dado like a esta publicación."
        )

    # Insertar like
    new_like = Like(post_id=post_id, user_id=user.id)
    db.add(new_like)
    try:
        await db.commit()
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=500, detail=f"Error al dar like a la publicación: {e}"
        )
    return MessageResponse(msg="Like agregado con éxito.", data=None)

@interactions_router.delete(
    "/{post_id}/like",
    response_model=MessageResponse[None],
    summary="Quitar like de una publicación",
    dependencies=[Depends(current_active_user)]
)
async def unlike_post(
    post_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
    user: User = Depends(current_active_user),
):
    """
    Elimina el like del usuario autenticado en el post indicado.
    """
    # Buscar like existente
    like = await db.execute(
        select(Like).where(Like.post_id == post_id, Like.user_id == user.id)
    )
    like = like.scalar_one_or_none()
    if not like:
        raise HTTPException(
            status_code=404, detail="No has dado like a esta publicación."
        )

    # Eliminar y confirmar
    try:
        await db.delete(like)
        await db.commit()
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=500, detail=f"Error al quitar el like de la publicación: {e}"
        )

    return MessageResponse(msg="Like eliminado con éxito.", data=None)

@interactions_router.delete(
    "/comments/{comment_id}",
    response_model=MessageResponse[None],
    status_code=status.HTTP_200_OK,
    summary="Eliminar un comentario por ID",
    dependencies=[Depends(current_active_user)]
)
async def delete_comment(
    comment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
    user: User = Depends(current_active_user),
):
    """
    Elimina un comentario. Solo su autor (o potencialmente un admin si se amplía la lógica)
    puede hacerlo.
    """
    # Verificar existencia
    comment = await db.get(Comment, comment_id)
    if not comment:
        raise HTTPException(status_code=404, detail="Comentario no encontrado.")

    # Autorización simple: autor == usuario
    if comment.user_id != user.id:
        raise HTTPException(
            status_code=403, detail="No tienes permiso para eliminar este comentario."
        )

    # Borrado
    try:
        await db.delete(comment)
        await db.commit()
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=500, detail=f"Error al eliminar el comentario: {e}"
        )

    return MessageResponse(msg="Comentario eliminado con éxito.", data=None)