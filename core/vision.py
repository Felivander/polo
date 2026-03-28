"""
Polo — Vision (Phase 2)
Calls Moondream2 via Ollama to describe the user's current activity.
"""

from __future__ import annotations
import io
import asyncio
from PIL import Image
from ollama import AsyncClient

import config

# Use a shared client for efficiency
_client = AsyncClient(host=config.OLLAMA_HOST)

async def _image_to_bytes(image: Image.Image) -> bytes:
    """Convert PIL Image to JPEG bytes, downscaled for vision model."""
    # Moondream2 works fine with lower resolution. 
    # Max 720p is more than enough and faster to transmit/process.
    max_size = (1280, 720)
    if image.width > max_size[0] or image.height > max_size[1]:
        image.thumbnail(max_size, Image.Resampling.LANCZOS)
    
    buf = io.BytesIO()
    image.save(buf, format="JPEG", quality=80)
    return buf.getvalue()

async def describe_screen(image: Image.Image) -> str:
    """
    Describe what the user is doing based on a screenshot.
    Calls Moondream2 via Ollama AsyncClient.
    """
    try:
        image_bytes = await _image_to_bytes(image)
        
        response = await _client.chat(
            model=config.MOONDREAM_MODEL,
            messages=[{
                "role": "user",
                "content": "Describe en máximo 10 palabras qué está haciendo el usuario",
                "images": [image_bytes]
            }]
        )
        
        description = response.get("message", {}).get("content", "").strip()
        
        # Clean up common Moondream filler if present
        if description.lower().startswith("el usuario"):
            # sometimes helpful, keeps it brief
            pass

        return description or "Actividad desconocida"

    except Exception as e:
        if config.DEV_MODE:
            print(f"[Vision] Error: {e}")
        return "[Error de visión]"
