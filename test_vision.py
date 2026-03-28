import asyncio
import mss
from PIL import Image
import sys
import os

# Add parent dir to path so we can import core and config
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.vision import describe_screen

async def test_vision():
    print("Capturando pantalla para prueba de visión...")
    with mss.mss() as sct:
        monitor = sct.monitors[1]
        raw = sct.grab(monitor)
        img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
    
    print("Enviando a Moondream via Ollama...")
    description = await describe_screen(img)
    print(f"\nResultado: {description}\n")

if __name__ == "__main__":
    try:
        asyncio.run(test_vision())
    except Exception as e:
        print(f"Error en el test: {e}")
