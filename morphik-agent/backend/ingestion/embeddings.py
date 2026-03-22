"""
Embedding generation.

Text chunks  → sentence-transformers (local, no API key needed)
Image chunks → vision LLM describes the page → embed the description
              (ColPali-style: understand visual content, not just OCR)
"""
import base64
import io
import asyncio
from functools import lru_cache
from typing import Optional

import litellm
from PIL import Image

from config import get_settings

settings = get_settings()


@lru_cache(maxsize=1)
def _get_encoder():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer("all-MiniLM-L6-v2")  # 384-dim, fast, local


async def embed_text(text: str) -> list[float]:
    """Embed using local sentence-transformers model (no API key needed)."""
    encoder = _get_encoder()
    vec = await asyncio.to_thread(encoder.encode, text, normalize_embeddings=True)
    return vec.tolist()


async def describe_image(image_b64: str, media_type: str = "image/png") -> str:
    """
    Use the vision LLM to produce a rich textual description of an image/page.
    This is our ColPali-style visual understanding step.
    """
    response = await asyncio.to_thread(
        litellm.completion,
        model=settings.llm_model,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{media_type};base64,{image_b64}",
                        },
                    },
                    {
                        "type": "text",
                        "text": (
                            "You are analyzing a document page. Provide a thorough description "
                            "of all content visible: text, tables, charts, diagrams, figures, "
                            "and any visual elements. Include all numbers, labels, legends, "
                            "and key relationships you observe. Be comprehensive — this "
                            "description will be used for semantic search."
                        ),
                    },
                ],
            }
        ],
        max_tokens=1024,
    )
    return response.choices[0].message.content


async def embed_image(image_b64: str, media_type: str = "image/png") -> tuple[str, list[float]]:
    """
    Describe an image with the vision model then embed the description.
    Returns (description, embedding).
    """
    description = await describe_image(image_b64, media_type)
    embedding = await embed_text(description)
    return description, embedding


def resize_image_b64(image_b64: str, max_dim: int = 1024) -> tuple[str, str]:
    """Resize image to fit within max_dim, return new b64 and media_type."""
    data = base64.b64decode(image_b64)
    img = Image.open(io.BytesIO(data))
    img.thumbnail((max_dim, max_dim))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    new_b64 = base64.standard_b64encode(buf.getvalue()).decode()
    return new_b64, "image/png"
