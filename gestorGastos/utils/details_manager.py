import json
import os
import pandas as pd

DETAILS_PATH = os.path.join("documents", "ticket_details.json")

def load_details():
    """Carga los detalles de los tickets desde el JSON."""
    if os.path.exists(DETAILS_PATH):
        try:
            with open(DETAILS_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_details_map(details_map):
    """Guarda el mapa completo de detalles en el JSON."""
    os.makedirs(os.path.dirname(DETAILS_PATH), exist_ok=True)
    with open(DETAILS_PATH, "w", encoding="utf-8") as f:
        json.dump(details_map, f, ensure_ascii=False, indent=2)

def append_details(uuid, items):
    """Añade o actualiza los detalles para un UUID específico."""
    details = load_details()
    if items:
        details[uuid] = items
        save_details_map(details)

def sync_details(valid_uuids):
    """
    Sincroniza el JSON de detalles con los UUIDs válidos del Excel.
    Elimina entradas en el JSON que no tengan un UUID correspondiente en la lista.
    """
    details = load_details()
    original_count = len(details)
    
    # Filtrar solo las claves que están en valid_uuids
    # valid_uuids debe ser un set o lista de strings
    clean_details = {k: v for k, v in details.items() if k in valid_uuids}
    
    if len(clean_details) != original_count:
        save_details_map(clean_details)
        print(f"🧹 Sincronización completada: {original_count - len(clean_details)} tickets eliminados del detalle.")
    else:
        print("✅ Detalles sincronizados (no hubo cambios).")
