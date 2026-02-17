import streamlit as st
from config.settings import OLLAMA_MODEL_VISION, OLLAMA_MODEL_CHAT
import ollama
from PIL import Image
import io
import base64
import fitz # PyMuPDF

def generate_receipt_json(file_bytes, mime_type):
    """
    Generates receipt JSON using Ollama (Local AI).
    """
    try:
        # Ollama Vision (Llava/Llama3.2-Vision) requires base64 or bytes
        # Note: PDF support in Ollama vision is tricky, usually requires Image conversion.
        
        if mime_type == "application/pdf":
            try:
                # Convert PDF to Image (Page 1)
                doc = fitz.open(stream=file_bytes, filetype="pdf")
                page = doc.load_page(0) # First page
                pix = page.get_pixmap()
                file_bytes = pix.tobytes("png") # Update bytes to be PNG image
            except Exception as e:
                return f"Error convirtiendo PDF para Ollama: {str(e)}"
        else:
            # IMAGEN (JPG, PNG, HEIC, WEBP)
            try:
                img = Image.open(io.BytesIO(file_bytes))
                # Convert to RGB to avoid issues with RGBA/P formats in some cases
                if img.mode in ('RGBA', 'P'):
                    img = img.convert('RGB')
                    
                img_byte_arr = io.BytesIO()
                img.save(img_byte_arr, format='PNG')
                file_bytes = img_byte_arr.getvalue()
            except Exception as e:
                return f"Error procesando imagen para Ollama: {str(e)}"
        
        prompt = """
        Analiza este ticket (puede estar en cualquier idioma, borroso, con sombras, arrugado).
        Intenta EXTRACTAR TODOS LOS DATOS VISIBLES.
        No rechaces ninguna imagen. Si ves texto, extráelo.
        Extrae: Comercio, Fecha (DD/MM/YYYY), Total, IVA %, Cuota IVA, Categoría, Artículos (ignora basura).
        
        REGLAS MATEMÁTICAS CRÍTICAS:
        1. total = base + cuota_iva. SIEMPRE.
        2. total = SUMA DE LOS PRECIOS DE LOS items. SIEMPRE.
        3. Si hay discrepancias, PRIORIZA la suma de los items individuales.
        4. Si no ves el IVA explícito, calcúlalo o ponlo a 0, pero mantén la coherencia total = base + cuota_iva.
        
        REGLAS PARA CATEGORÍA (Elige UNA):
        - Alimentación: Supermercado, comida.
        - Salud: Farmacia, médico.
        - Transporte: Gasolina, parking, taxi, viaje.
        - Ocio: Restaurante, cine, hotel.
        - Hogar: Muebles, limpieza, ferretería.
        - Tecnología: Electrónica, informática.
        - Ropa: Moda, calzado.
        - Otros: Solo si no aplica ninguna.
        Responde SOLO con un JSON válido:
        {
          "comercio": "Nombre",
          "fecha": "DD/MM/YYYY",
          "total": 0.00,
          "base": 0.00,
          "iva_percent": 0.0, 
          "cuota_iva": 0.00,
          "categoria": "Categoría_Elegida",
          "items": [{"producto": "nombre", "precio": 0.00}]
        }
        
        ROBUSTEZ:
        - Categoría: MIRA LOS ITEMS. Comida=Alimentación. Gasolina=Transporte. Restaurante=Ocio. Auriculares=Tecnología.
        - Items: IGNORA "Bizum", "Visa", "Efectivo", "Tarjeta", "Cambio", "Entregado". IGNORA "Le atendió...", "Cajero...".
        - LIMPIEZA DE NOMBRES: Quita códigos de barras, números raros al inicio, "PVP", "KG". Deja solo el NOMBRE DEL PRODUCTO (ej: "Coca Cola Zero" NO "12345 Coca Cola").
        - PRECIOS: Busca el número al final de la línea del producto. Cuidado con los descuentos.
        - Solo lista los PRODUCTOS REALES con su PRECIO.
        """

        response = ollama.chat(
            model=OLLAMA_MODEL_VISION,
            messages=[{
                'role': 'user',
                'content': prompt,
                'images': [file_bytes]
            }],
            format='json', # Forces JSON mode if model supports it
            options={
                'temperature': 0,
                'num_predict': 4096 # Increase token limit to prevent truncation
            }
        )
        
        return response['message']['content']
        
    except Exception as e:
        if "pull" in str(e):
            return f"Error: El modelo '{OLLAMA_MODEL_VISION}' no está instalado. Ejecuta 'ollama pull {OLLAMA_MODEL_VISION}' en tu terminal."
        if "Connection refused" in str(e):
             return "Error: No se puede conectar a Ollama. Asegúrate de que la aplicación está corriendo."
        return f"Error Ollama: {str(e)}"

def query_chat_assistant(prompt, context_text):
    """
    Queries the chat assistant using Ollama.
    """
    try:
        full_prompt = f"""
        Eres un asistente financiero útil.
        Usa este contexto de gastos:
        {context_text}
        
        Responde a la pregunta: "{prompt}"
        """
        
        response = ollama.chat(
            model=OLLAMA_MODEL_CHAT,
            messages=[{'role': 'user', 'content': full_prompt}],
            options={'temperature': 0.7}
        )
        return response['message']['content']
    except Exception as e:
         if "pull" in str(e):
            return f"Error: El modelo '{OLLAMA_MODEL_CHAT}' no está instalado. Ejecuta 'ollama pull {OLLAMA_MODEL_CHAT}'."
         return f"Error Ollama: {str(e)}"
