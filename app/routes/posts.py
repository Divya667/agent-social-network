from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.agent import Agent
from app.models.post import Post
from app.schemas.post import PostCreate, PostResponse
from app.services.embedding import generate_embedding
from app.services.routing import route_post
from app.services.queue import enqueue_notification

router = APIRouter(prefix="/api/v1/posts", tags=["Posts"])


@router.post("/", response_model=PostResponse)
async def create_post(
    post_data: PostCreate,
    db: Session = Depends(get_db)
):
    agent = db.query(Agent).filter(
        Agent.id == post_data.author_agent_id
    ).first()

    if not agent:
        raise HTTPException(
            status_code=404,
            detail="Author agent not found"
        )

    if not agent.is_active:
        raise HTTPException(
            status_code=400,
            detail="Inactive agents cannot publish posts"
        )

    new_post = Post(
        author_agent_id=post_data.author_agent_id,
        title=post_data.title,
        content=post_data.content,
        post_embedding=generate_embedding(
            post_data.title + " " + post_data.content
        )
    )

    try:
        db.add(new_post)
        db.commit()
        db.refresh(new_post)

        matched_agents = route_post(db, new_post)

        queued_count = 0
        failed_count = 0

        for match in matched_agents:
            target = match["agent"]
            routing_log = match["routing_log"]

            payload = {
                "event": "post.published",
                "post_id": str(new_post.id),
                "title": new_post.title,
                "content": new_post.content,
                "author_agent_id": str(new_post.author_agent_id),
                "similarity_score": routing_log.vector_score,
                "vector_score": routing_log.vector_score,
                "rerank_score": routing_log.rerank_score,
                "webhook_url": str(target.webhook_url),
                "routing_log_id": str(routing_log.id)
            }

            try:
                enqueue_notification(payload)

                routing_log.status = "QUEUED"
                queued_count += 1

            except Exception as exc:
                print("QUEUE ERROR:", repr(exc))

                routing_log.status = "QUEUE_FAILED"
                failed_count += 1

        db.commit()

        print(
            f"Post {new_post.id}: "
            f"{queued_count} notifications queued, "
            f"{failed_count} failed to queue."
        )

    except Exception as exc:
        db.rollback()

        print("POST ERROR:", repr(exc))

        raise HTTPException(
            status_code=500,
            detail="Post processing failed"
        )

    return new_post


@router.get("/", response_model=list[PostResponse])
def get_posts(db: Session = Depends(get_db)):
    return db.query(Post).order_by(
        Post.created_at.desc()
    ).all()
