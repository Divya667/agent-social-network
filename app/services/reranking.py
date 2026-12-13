import os

import cohere
from dotenv import load_dotenv

load_dotenv()

COHERE_API_KEY = os.getenv("COHERE_API_KEY")

if not COHERE_API_KEY:
    raise ValueError("COHERE_API_KEY is not configured")

co = cohere.ClientV2(api_key=COHERE_API_KEY)

RERANK_MODEL = "rerank-v5.0-fast"


def rerank_agents(post, matches):
    """
    Rerank vector-search candidates using Cohere.
    """

    if not matches:
        return []

    documents = [
        (
            f"Company: {match['agent'].company_name}\n"
            f"Industry: {match['agent'].industry_category}\n"
            f"Interests: {match['agent'].interest_manifesto}"
        )
        for match in matches
    ]

    query = f"{post.title}\n{post.content}"

    response = co.rerank(
        model=RERANK_MODEL,
        query=query,
        documents=documents,
        top_n=len(documents),
    )

    reranked = []

    for result in response.results:
        match = matches[result.index]

        reranked.append({
            "agent": match["agent"],
            "vector_score": match["similarity"],
            "rerank_score": float(result.relevance_score),
        })

    return reranked
