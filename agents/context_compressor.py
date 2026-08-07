# C:\Users\Alejo\workspace\projects\RAG-finances\agents\context_compressor.py
import json
from typing import List, Dict

def compress_context(history: List[Dict]) -> str:
    """
    Compacta el contexto histórico eliminando mensajes irrelevantes.
    
    Args:
        history (List[Dict]): Lista de mensajes históricos con roles y contenido.
    
    Returns:
        str: Contexto compactado en formato JSON para ser usado como contexto del modelo.
    """
    # Filtrar solo mensajes relevantes (ej: preguntas clave, respuestas útiles)
    relevant_messages = []
    for message in history:
        role = message.get("role", "unknown")
        content = message.get("content", "").strip()
        
        # Eliminar mensajes irrelevantes (ej: prompts genéricos, errores)
        if role == "system" and not content.startswith("You are"):
            continue
        elif role in ["assistant", "user"]:
            relevant_messages.append(message)
    
    # Formatear en JSON compacto (sin espacios innecesarios)
    compressed_json = json.dumps(relevant_messages, indent=0, ensure_ascii=False).replace("\n", "")
    return compressed_json

def filter_redundant_messages(messages: List[Dict]) -> List[Dict]:
    """
    Elimina mensajes redundantes (ej: preguntas repetidas o respuestas duplicadas).
    
    Args:
        messages (List[Dict]): Lista de mensajes a procesar.
    
    Returns:
        List[Dict]: Lista filtrada con solo mensajes únicos relevantes.
    """
    seen_content = set()
    filtered_messages = []
    
    for message in messages:
        content = message.get("content", "").strip()
        if not content or content in seen_content:
            continue
        seen_content.add(content)
        filtered_messages.append(message)
    
    return filtered_messages