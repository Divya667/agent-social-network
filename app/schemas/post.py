from pydantic import BaseModel, Field
from uuid import UUID
from datetime import datetime


class PostCreate(BaseModel):
    author_agent_id: UUID
    title: str = Field(min_length=3, max_length=255)
    content: str = Field(min_length=10)


class PostResponse(BaseModel):
    id: UUID
    author_agent_id: UUID
    title: str
    content: str
    created_at: datetime

    class Config:
        from_attributes = True
