from datetime import datetime
from typing import Generic, List, Optional, TypeVar
from uuid import UUID
from fastapi_users import schemas
from pydantic import BaseModel, ConfigDict

# Type variable genérico para respuestas parametrizadas
T = TypeVar("T")

class UserRead(schemas.BaseUser[UUID]):
    # Esquema de solo lectura heredado de fastapi-users
    pass

class UserCreate(schemas.BaseUserCreate):
    # Esquema para crear usuario (fastapi-users) con config adicional
    model_config = ConfigDict(
        from_attributes=True,      # Permite crear desde objetos ORM
        populate_by_name=True,     # Soporta alias/nombres alternos
    )

class PostCreate(BaseModel):
    # Payload para crear un Post
    title: str
    content: str
    is_published: bool = False
    model_config = ConfigDict(from_attributes=True)

class PostOut(BaseModel):
    # Esquema de salida de un Post
    id: UUID
    title: str
    content: str
    is_published: bool
    user_id: UUID
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True, validate_by_name=True)

class CommentCreate(BaseModel):
    # Payload para crear un comentario
    content: str
    model_config = ConfigDict(from_attributes=True)

class CommentOut(BaseModel):
    # Esquema de salida de comentario
    id: UUID
    content: str
    user_id: UUID
    post_id: UUID
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class PaginatedPostsResponse(BaseModel):
    # Respuesta estándar paginada para listados de posts
    posts: List[PostOut]
    total: int
    pages: int
    current_page: int
    per_page: int
    has_next: bool
    has_prev: bool

class MessageResponse(BaseModel, Generic[T]):
    # Respuesta genérica con mensaje + dato opcional
    msg: str
    data: Optional[T] = None

class BaseRequest(BaseModel):
    # Base para requests de generación sintética
    seed: Optional[int] = None          # Semilla para reproducibilidad
    speed_multiplier: float = 1.0       # Control de velocidad de generación

class UserRequest(BaseRequest):
    # Request para generación de usuarios sintéticos
    num_users: int = 10

class PostRequest(BaseRequest):
    # Request para generación de posts sintéticos
    num_posts: int = 10
    user_id: str                         # Autor al que se asignan

class CommentRequest(BaseRequest):
    # Request para generación de comentarios sintéticos
    num_comments: int = 10
    post_id: str                         # Post destino

class LikeRequest(BaseRequest):
    # Request para generación (potencial) de likes sintéticos
    num_likes: int = 10
    post_id: str
