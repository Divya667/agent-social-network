from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.agent import Agent
from app.models.post import Post
from app.models.routing_log import RoutingLog
from app.schemas.post import PostCreate, PostResponse
from app.services.embedding import generate_embedding
from app.services.routing import route_post
from app.services.notification import send_notification

router = APIRouter(prefix="/api/v1/posts", tags=["Posts"])


@router.post("/", response_model=PostResponse)
async def create_post(post_data: PostCreate, db: Session = Depends(get_db)):

    agent = db.query(Agent).filter(
        Agent.id == post_data.author_agent_id
    ).first()

    if not agent:
        raise HTTPException(status_code=404, detail="Author agent not found")

    if not agent.is_active:
        raise HTTPException(status_code=400, detail="Inactive agents cannot publish posts")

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

        for match in matched_agents:
            target = match["agent"]
            routing_log = match["routing_log"]

            payload = {
                "event": "post.published",
                "post_id": str(new_post.id),
                "title": new_post.title,
                "content": new_post.content,
                "author_agent_id": str(new_post.author_agent_id),
                "similarity_score": match["score"]
            }

            try:
                await send_notification(target.webhook_url, payload)
                routing_log.status = "NOTIFIED"
            except Exception as exc:
                print("WEBHOOK DELIVERY ERROR:", repr(exc))
                routing_log.status = "FAILED"

            db.commit()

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
    return db.query(Post).order_by(Post.created_at.desc()).all()
