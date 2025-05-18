from datetime import datetime
from typing import Generic, List, Optional, TypeVar
from uuid import UUID
from fastapi_users import schemas
from pydantic import BaseModel, ConfigDict

T = TypeVar("T")

class UserRead(schemas.BaseUser[UUID]):
    pass

class UserCreate(schemas.BaseUserCreate):
    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
    )

class PostCreate(BaseModel):
    title: str
    content: str
    is_published: bool = False
    model_config = ConfigDict(from_attributes=True)

class PostOut(BaseModel):
    id: UUID
    title: str
    content: str
    is_published: bool
    user_id: UUID
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True, validate_by_name=True)

class CommentCreate(BaseModel):
    content: str
    model_config = ConfigDict(from_attributes=True)

class CommentOut(BaseModel):
    id: UUID
    content: str
    user_id: UUID
    post_id: UUID
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class PaginatedPostsResponse(BaseModel):
    posts: List[PostOut]
    total: int
    pages: int
    current_page: int
    per_page: int
    has_next: bool
    has_prev: bool

class MessageResponse(BaseModel, Generic[T]):
    msg: str
    data: Optional[T] = None

class BaseRequest(BaseModel):
    seed: Optional[int] = None
    speed_multiplier: float = 1.0

class UserRequest(BaseRequest):
    num_users: int = 10

class PostRequest(BaseRequest):
    num_posts: int = 10
    user_id: str

class CommentRequest(BaseRequest):
    num_comments: int = 10
    post_id: str

class LikeRequest(BaseRequest):
    num_likes: int = 10
    post_id: str
