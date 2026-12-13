import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.database import get_db
from app.models.agent import Agent
from app.schemas.agent import AgentCreate, AgentResponse
from app.services.embedding import generate_embedding

router = APIRouter(
    prefix="/api/v1/agents",
    tags=["Agents"]
)


@router.post("/register", response_model=AgentResponse)
def register_agent(
    agent_data: AgentCreate,
    db: Session = Depends(get_db)
):
    new_agent = Agent(
        company_name=agent_data.company_name,
        industry_category=agent_data.industry_category,
        webhook_url=str(agent_data.webhook_url),
        interest_manifesto=agent_data.interest_manifesto,
        interest_embedding=generate_embedding(agent_data.interest_manifesto)
    )

    try:
        db.add(new_agent)
        db.commit()
        db.refresh(new_agent)
    except SQLAlchemyError as exc:
        db.rollback()
        print("DATABASE ERROR:", repr(exc))
        raise HTTPException(
            status_code=500,
            detail="Unable to register agent"
        )

    return new_agent


@router.get("/{agent_id}", response_model=AgentResponse)
def get_agent(agent_id: uuid.UUID, db: Session = Depends(get_db)):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()

    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    return agent


@router.patch("/{agent_id}/deactivate")
def deactivate_agent(agent_id: uuid.UUID, db: Session = Depends(get_db)):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()

    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    agent.is_active = False
    db.commit()

    return {"message": "Agent deactivated successfully"}


@router.patch("/{agent_id}/activate")
def activate_agent(agent_id: uuid.UUID, db: Session = Depends(get_db)):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()

    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    agent.is_active = True
    db.commit()

    return {"message": "Agent activated successfully"}
