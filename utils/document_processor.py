from PIL import Image
import io
import pillow_heif

# Register HEIC opener
pillow_heif.register_heif_opener()

def process_receipt(file_bytes, mime_type="image/jpeg"):
    try:
        # 3. Llamada a través de la Interfaz Unificada (Ollama)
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