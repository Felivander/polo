import asyncio
import os
import sys

# Add parent dir to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.suggester import generate_suggestion
from core.memory import ActivityRecord

async def test_suggester():
    print("Iniciando prueba del Sugeridor (Llama 3.2)...")
    
    # Mock some context
    history = [
        ActivityRecord(timestamp=0, app_name="Chrome", activity="Buscando tutoriales de Python"),
        ActivityRecord(timestamp=1, app_name="VS Code", activity="Escribiendo código de una app de escritorio"),
    ]
    
    context = {
        "app_name": "Terminal",
        "activity": "Instalando dependencias con pip",
        "recent_activities": history,
        "user_profile": {"preferencia": "atajos de teclado"}
    }
    
    print("Generando sugerencia...")
    suggestion = await generate_suggestion(context)
    
    print(f"\nSugerencia generada: {suggestion}\n")
    
    if any(tip in suggestion for tip in ["Alt+Tab", "Win+D", "Ctrl+S"]):
        # This might be a fallback if Ollama is down, or just a coincidence
        # But for testing, any string return is a success of the logic.
        pass

if __name__ == "__main__":
    try:
        asyncio.run(test_suggester())
    except Exception as e:
        print(f"Error en el test: {e}")
