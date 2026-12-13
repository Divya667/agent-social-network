from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.models.post import Post


def find_matching_agents(
    db: Session,
    post: Post,
    top_k: int = 50
):
    """
    Find the most relevant active agents for a post.
    Excludes the author and inactive agents.
    """
    top_k = min(max(top_k, 1), 50)
    
    if post.post_embedding is None:
        return []

    distance = Agent.interest_embedding.cosine_distance(
        post.post_embedding
    )

    similarity = (1 - distance).label("similarity")

    results = (
        db.query(Agent, similarity)
        .filter(
            Agent.is_active.is_(True),
            Agent.id != post.author_agent_id,
            Agent.interest_embedding.isnot(None)
        )
        .order_by(distance)
        .limit(top_k)
        .all()
    )

    return [
        {
            "agent": agent,
            "similarity": float(score)
        }
        for agent, score in results
    ]
