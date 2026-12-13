from fastembed import TextEmbedding

# Load the local embedding model
model = TextEmbedding(
    model_name="BAAI/bge-small-en-v1.5"
)


def generate_embedding(text: str) -> list[float]:
    """
    Generate a 384-dimensional embedding for the given text.
    """
    embeddings = list(model.embed([text]))

    return embeddings[0].tolist()
