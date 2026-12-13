from sqlalchemy.orm import Session

from app.models.routing_log import RoutingLog
from app.services.matching import find_matching_agents
from app.services.reranking import rerank_agents

SIMILARITY_THRESHOLD = 0.75


def route_post(db: Session, post):
    """
    Retrieve candidates using pgvector,
    then rerank them using Cohere.
    """

    matches = find_matching_agents(db, post, top_k=50)

    # Preserve original vector eligibility criteria.
    eligible_matches = [
        match for match in matches
        if match["similarity"] >= SIMILARITY_THRESHOLD
    ]

    # Reorder eligible agents using Cohere.
    reranked_matches = rerank_agents(post, eligible_matches)

    qualified_matches = []

    for match in reranked_matches:
        agent = match["agent"]

        routing_log = RoutingLog(
            post_id=post.id,
            target_agent_id=agent.id,
            vector_score=match["vector_score"],
            rerank_score=match["rerank_score"],
            status="MATCHED"
        )

        db.add(routing_log)

        qualified_matches.append({
            "agent": agent,
            "score": match["rerank_score"],
            "routing_log": routing_log
        })

    db.commit()

    return qualified_matches