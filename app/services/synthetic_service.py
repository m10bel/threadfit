import uuid
from app.db import Batch, Post, Comment
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status
from app.db.models import User
from app.services.auth_service import get_user_manager
from app.routes.schemas import UserCreate

from faker import Faker

fake = Faker()

def set_fake_seed(seed: int | None):
    """
    Permite fijar una semilla para Faker y así obtener datos reproducibles.
    """
    if seed is not None:
        fake.seed_instance(seed)

async def create_batch(db: AsyncSession, user_id: str) -> str:
    """
    Crea un registro Batch asociado a un usuario para agrupar operaciones
    (por ejemplo generación masiva de datos sintéticos).
    Retorna el ID del batch creado.
    Maneja rollback en caso de error y lanza HTTPException para FastAPI.
    """
    batch_id = str(uuid.uuid4())
    new_batch = Batch(id=batch_id, user_id=user_id)
    db.add(new_batch)
    try:
        await db.commit()
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al crear el batch: {e}",
        )
    return batch_id

async def create_fake_user(
    db: AsyncSession,
    user_manager=None,
) -> User:
    """
    Crea un usuario falso usando FastAPI Users.
    Si no se pasa user_manager, lo obtiene del generador get_user_manager().
    Retorna la instancia de User creada.
    """
    user_data = {
        "email": fake.email(),
        "password": fake.password(length=10),
    }
    # Obtener user_manager si no fue proporcionado
    if user_manager is None:
        async for um in get_user_manager():
            user_manager = um
            break

    user_create = UserCreate(**user_data)
    try:
        # safe=True evita exponer campos sensibles
        user = await user_manager.create(user_create, safe=True, request=None)
    except Exception as e:
        raise RuntimeError(f"Error al crear usuario con FastAPI Users: {e}")

    return user

async def create_fake_post(db: AsyncSession, user_id: str) -> Post:
    """
    Crea una publicación falsa (Post) asociada a un usuario.
    Confirma la transacción y refresca la instancia para disponer de campos generados.
    """
    post_data = {
        "title": fake.sentence(),
        "content": fake.paragraph(),
        "is_published": True,
        "user_id": user_id,
    }
    new_post = Post(**post_data)
    db.add(new_post)
    try:
        await db.commit()
        await db.refresh(new_post)  # Asegura que obtenemos valores definitivos (ej. timestamps)
    except Exception as e:
        await db.rollback()
        raise RuntimeError(f"Error al crear publicación: {e}")
    return new_post

async def create_fake_comment(db: AsyncSession, user_id: str, post_id: str) -> Comment:
    """
    Crea un comentario falso asociado a un post y usuario.
    Realiza commit y refresh; rollback en caso de error.
    """
    comment_data = {
        "content": fake.sentence(),
        "post_id": post_id,
        "user_id": user_id,
    }
    new_comment = Comment(**comment_data)
    db.add(new_comment)
    try:
        await db.commit()
        await db.refresh(new_comment)
    except Exception as e:
        await db.rollback()
        raise RuntimeError(f"Error al crear comentario: {e}")
    return new_comment