import time
import os
import sys

# Add parent dir to path so we can import core and config
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.memory import Memory
import config

def test_memory():
    print("Iniciando prueba de memoria (SQLite)...")
    mem = Memory()
    
    # Check if DB file exists
    if os.path.exists(config.DB_PATH):
        print(f"✓ Base de datos encontrada en: {config.DB_PATH}")
    else:
        print(f"✗ Error: No se encontró la base de datos en {config.DB_PATH}")
        return

    # Record some test data
    print("Registrando actividad de prueba...")
    mem.record("TestApp", "Usuario está probando la persistencia SQLite")
    
    # Retrieve
    recent = mem.recent(5)
    print(f"Registros recuperados ({len(recent)}):")
    for r in recent:
        print(f"  - [{r.app_name}] {r.activity} ({r.timestamp})")
    
    summary = mem.summary()
    print(f"Resumen: {summary}")
    
    if summary["total"] > 0:
        print("\n✓ Prueba de persistencia exitosa.")
    else:
        print("\n✗ Error: No se recuperaron datos.")

if __name__ == "__main__":
    test_memory()
