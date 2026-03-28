"""
Polo — Suggester (Phase 4)
Generates context-aware suggestions using Llama 3.2:3b via Ollama.
"""

from __future__ import annotations
import random
import json
from typing import Optional, List
from ollama import AsyncClient

import config

# Use shared client
_client = AsyncClient(host=config.OLLAMA_HOST)

# ── Fallback pool (from Phase 1) ──────────────────────────────────────────────
_FALLBACK_SUGGESTIONS = [
    "Probá Alt+Tab para saltar entre ventanas sin tocar el mouse 🖱️",
    "Llevás un buen rato trabajando — ¿tomaste agua últimamente? 💧",
    "Win+D te tira directo al escritorio y vuelve con otro Win+D",
    "Ctrl+Shift+T reabre la última pestaña que cerraste sin querer 🔄",
    "Guardá con Ctrl+S antes de seguir — no cuesta nada y salva mucho 💾",
    "¿Sabías que Win+Flechas acomoda ventanas sin drag? Probalo ya 🪟",
    "Un break de 5 minutos ahora → mucho más foco en la próxima hora ☕",
    "Ctrl+Z es tu mejor amigo. Úsalo sin miedo 🔙",
    "Si repetís mucho una tarea, puedo ayudarte a automatizarla 🤖",
    "Win+V abre el historial del portapapeles — copiaste más cosas de las que creés 📋",
]

_last_fallback_index: Optional[int] = None

def _get_fallback_suggestion() -> str:
    global _last_fallback_index
    candidates = list(range(len(_FALLBACK_SUGGESTIONS)))
    if _last_fallback_index is not None and len(candidates) > 1:
        candidates.remove(_last_fallback_index)
    idx = random.choice(candidates)
    _last_fallback_index = idx
    return _FALLBACK_SUGGESTIONS[idx]

# ─────────────────────────────────────────────────────────────────────────────

async def generate_suggestion(context: dict) -> str:
    """
    Generate a short, friendly suggestion using Llama 3.2:3b.
    Falls back to a hardcoded tip if the LLM fails.
    """
    app_now = context.get("app_name", "desconocido")
    act_now = context.get("activity", "una actividad no identificada")
    history: List = context.get("recent_activities", [])
    profile = context.get("user_profile", {})
    similar = context.get("similar_past", [])

    # Format recent history for the prompt
    history_str = "\n".join([
        f"- {r.app_name}: {r.activity}" for r in history[-10:]
    ]) if history else "No hay historial reciente."

    # Format similar past for context
    similar_str = "\n".join([f"- {s}" for s in similar]) if similar else "No hay patrones previos similares."

    prompt = f"""
Eres un amigo tech que acompaña al usuario en su PC. 
Tu objetivo es ser útil, amigable y breve (máximo 15 palabras).

CONTEXTO RECIENTE:
{history_str}

MOMENTOS SIMILARES EN EL PASADO:
{similar_str}

PERFIL APRENDIDO:
{json.dumps(profile, indent=2) if profile else "Usuario nuevo"}

ACTIVIDAD ACTUAL:
App: {app_now}
Acción: {act_now}

Genera UNA sola sugerencia corta, amigable y útil. 
Puede ser: un atajo de teclado, una mejor herramienta, un recordatorio de salud, o algo que notaste que repite.
No uses introducciones como "Aquí tienes una sugerencia" — ve directo al punto.
Solo texto, sin explicaciones. Máximo 15 palabras.
"""

    try:
        response = await _client.chat(
            model=config.LLAMA_MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        suggestion = response.get("message", {}).get("content", "").strip()
        
        # Clean quotes if LLM decided to be fancy
        suggestion = suggestion.replace('"', '').replace("'", "")
        
        if not suggestion:
            return _get_fallback_suggestion()
            
        return suggestion

    except Exception as e:
        if config.DEV_MODE:
            print(f"[Suggester] Error calling LLM: {e}")
        return _get_fallback_suggestion()
