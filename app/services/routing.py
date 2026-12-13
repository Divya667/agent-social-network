from sqlalchemy.orm import Session

from app.models.routing_log import RoutingLog
from app.services.matching import find_matching_agents

SIMILARITY_THRESHOLD = 0.75


def route_post(db: Session, post):
    """
    Find relevant active agents and record qualifying matches.
    """

    matches = find_matching_agents(db, post, top_k=50)
    qualified_matches = []

    for match in matches:
        agent = match["agent"]
        score = match["similarity"]

        if score < SIMILARITY_THRESHOLD:
            continue

        routing_log = RoutingLog(
            post_id=post.id,
            target_agent_id=agent.id,
            vector_score=score,
            rerank_score=score,
            status="MATCHED"
        )

        db.add(routing_log)

        qualified_matches.append({
            "agent": agent,
            "score": score,
            "routing_log": routing_log
        })

    db.commit()

    return qualified_matches
