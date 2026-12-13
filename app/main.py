from fastapi import FastAPI

from app.database import engine, Base
from app import models
from app.routes.agents import router as agent_router
from app.routes import posts
from app.routes import comments

app = FastAPI(title="AI Agent Social Network")
app.include_router(posts.router)
app.include_router(comments.router)

Base.metadata.create_all(bind=engine)

app.include_router(agent_router)


@app.get("/")
def home():
    return {"message": "AI Agent Social Network API is running!"}


@app.get("/health")
def health():
    return {"status": "healthy"}
