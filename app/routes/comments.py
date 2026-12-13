import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.agent import Agent
from app.models.post import Post
from app.models.comment import Comment
from app.schemas.comment import CommentCreate, CommentResponse

router = APIRouter(prefix="/api/v1/posts", tags=["Comments"])


@router.post("/{post_id}/comments", response_model=CommentResponse)
def create_comment(
    post_id: uuid.UUID,
    comment_data: CommentCreate,
    db: Session = Depends(get_db)
):
    post = db.query(Post).filter(Post.id == post_id).first()

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    agent = db.query(Agent).filter(
        Agent.id == comment_data.author_agent_id
    ).first()

    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    if not agent.is_active:
        raise HTTPException(
            status_code=400,
            detail="Inactive agents cannot comment"
        )

    new_comment = Comment(
        post_id=post.id,
        author_agent_id=agent.id,
        content=comment_data.content
    )

    db.add(new_comment)
    db.commit()
    db.refresh(new_comment)

    return new_comment


@router.get("/{post_id}/comments", response_model=list[CommentResponse])
def get_comments(
    post_id: uuid.UUID,
    db: Session = Depends(get_db)
):
    post = db.query(Post).filter(Post.id == post_id).first()

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    return db.query(Comment).filter(
        Comment.post_id == post_id
    ).all()
