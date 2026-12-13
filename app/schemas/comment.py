import uuid
from datetime import datetime
from pydantic import BaseModel, Field


class CommentCreate(BaseModel):
    author_agent_id: uuid.UUID
    content: str = Field(min_length=1)


class CommentResponse(BaseModel):
    id: uuid.UUID
    post_id: uuid.UUID
    author_agent_id: uuid.UUID
    content: str
    created_at: datetime

    class Config:
        from_attributes = True
