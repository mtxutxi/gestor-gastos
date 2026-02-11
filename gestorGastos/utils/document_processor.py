from config.settings import client, MODEL_ID
from PIL import Image
from google.api_core.exceptions import ResourceExhausted
from google.genai import types
import io
import pillow_heif

# Register HEIC opener
pillow_heif.register_heif_opener()

def process_receipt(file_bytes, mime_type="image/jpeg"):
    try:
        content_part = None
        
        # 1. Determinar tipo de contenido
        if mime_type == "application/pdf":
            # PDF: Enviar bytes directos
            content_part = types.Part.from_bytes(data=file_bytes, mime_type="application/pdf")
        else:
            # IMAGEN (JPG, PNG, HEIC, WEBP)
            # Pillow maneja HEIC gracias a register_heif_opener()
            image = Image.open(io.BytesIO(file_bytes))
            content_part = image
        
        # 3. Llamada a través de la Interfaz Unificada (Gemini / Ollama)
        from utils.ai_interface import generate_receipt_json
        
        response_text = generate_receipt_json(file_bytes, mime_type)
        
        # DEBUG: Si esto sale en tu consola, la IA está respondiendo
        print(f"DEBUG IA: {response_text}") 
        
        return response_text
        
    except ResourceExhausted:
        return "Error: QUOTA_EXCEEDED"
    except Exception as e:
        error_msg = str(e).lower()
        if "exhausted" in error_msg or "quota" in error_msg or "429" in error_msg:
            return "Error: QUOTA_EXCEEDED"
            
        print(f"ERROR CRÍTICO: {str(e)}")
        return f"Error: {str(e)}"