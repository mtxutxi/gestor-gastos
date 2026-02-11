import streamlit as st
from config.settings import client, MODEL_ID, OLLAMA_MODEL_VISION, OLLAMA_MODEL_CHAT
from google.genai import types
import ollama
from PIL import Image
import io
import base64
import fitz # PyMuPDF

def get_current_provider():
    """Returns the selected AI provider from session_state, defaulting to 'Gemini'."""
    return st.session_state.get("ai_provider", "Gemini")

def generate_receipt_json(file_bytes, mime_type):
    """
    Generates receipt JSON using the selected provider.
    """
    provider = get_current_provider()
    
    # --- GEMINI IMPLEMENTATION ---
    if provider == "Gemini":
        try:
            content_part = None
            if mime_type == "application/pdf":
                content_part = types.Part.from_bytes(data=file_bytes, mime_type="application/pdf")
            else:
                image = Image.open(io.BytesIO(file_bytes))
                content_part = image
                
            prompt = """
            Analiza este ticket de compra. Puede estar en CUALQUIER idioma.
            IMPORTANTE:
            1. El ticket puede estar borroso, arrugado, con SOMBRAS o mala iluminación. NO lo rechaces por esto. Intenta leerlo igual.
            2. Intenta extraer toda la información posible. Si no encuentras un dato, déjalo en blanco. NO juzgues si es un ticket o no, tu trabajo es leer texto.
            3. Identifica el Comercio (nombre de la tienda).
            4. Fecha (DD/MM/YYYY).
            5. Total (Precio Total).
            5. IVA % (Porcentaje de IVA).
            6. Cuota IVA (€ importe IVA).
            8. Categoría: MIRA LOS PRODUCTOS PRIMERO. Si la mayoría son comida/bebida -> Alimentación. Si son medicamentos -> Salud. Si es gasolina -> Transporte. Si es un restaurante -> Ocio.
               - [Alimentación]: Supermercados, comida (Carrefour, Mercadona, Lidl).
               - [Salud]: Farmacia, médicos.
               - [Transporte]: Gasolina, taxi, parking, vuelo.
               - [Ocio]: Restaurantes, bares, cine, hotel.
               - [Hogar]: Ikea, Leroy Merlin, limpieza.
               - [Tecnología]: Electrónica, MediaMarkt.
               - [Ropa]: Zara, Primark, ropa, calzado.
               - [Otros]: Solo si NO encaja en ninguna (ej: papelería, correos).
            9. Artículos: Extrae SOLO los productos comprados con su precio.
               - IMPORTANTE: IGNORA TOTALMENTE líneas como "Total", "Visa", "Mastercard", "Efectivo", "Cambio", "Entregado", "Bizum", "Tarjeta".
               - IMPORTANTE: IGNORA nombres de empleados como "Le atendió: Verónica", "Cajero: 12", "Dependienta".
               - LIMPIEZA: Elimina códigos numéricos al principio (ej: "8480000123 Leche" -> "Leche").
               - PRECISIÓN: Asegúrate de que el precio corresponde a ESA línea. Si hay descuentos, usa el precio final pagado.
               - Solo quiero la lista de cosas que compré, NO cómo pagué ni quién me cobró.

            Devuelve estrictamente un objeto JSON con:
            {
              "comercio": "string",
              "fecha": "DD/MM/YYYY",
              "total": float,
              "base": float,
              "iva_percent": float, 
              "cuota_iva": float,
              "categoria": "string",
              "items": [
                {
                  "producto": "Nombre del producto",
                  "precio": 0.00
                }
              ]
            }
            """
            
            response = client.models.generate_content(
                model=MODEL_ID,
                contents=[prompt, content_part],
                config={'response_mime_type': 'application/json'}
            )
            return response.text
            
        except Exception as e:
            raise e

    # --- OLLAMA IMPLEMENTATION ---
    elif provider == "Ollama":
        try:
            # Ollama Vision (Llava/Llama3.2-Vision) requires base64 or bytes
            # Note: PDF support in Ollama vision is tricky, usually requires Image conversion.
            # For now, we'll try sending bytes if it's an image.
            
            if mime_type == "application/pdf":
                try:
                    # Convert PDF to Image (Page 1)
                    doc = fitz.open(stream=file_bytes, filetype="pdf")
                    page = doc.load_page(0) # First page
                    pix = page.get_pixmap()
                    file_bytes = pix.tobytes("png") # Update bytes to be PNG image
                    # Update mime (conceptually, though not used below except for logging if we did)
                except Exception as e:
                    return f"Error convirtiendo PDF para Ollama: {str(e)}"
            else:
                # IMAGEN (JPG, PNG, HEIC, WEBP)
                # Ollama Vision might not support HEIC natively. 
                # Convert to PNG/JPEG just in case to be safe.
                try:
                    img = Image.open(io.BytesIO(file_bytes))
                    # Convert to RGB to avoid issues with RGBA/P formats in some cases
                    if img.mode in ('RGBA', 'P'):
                        img = img.convert('RGB')
                        
                    img_byte_arr = io.BytesIO()
                    img.save(img_byte_arr, format='PNG')
                    file_bytes = img_byte_arr.getvalue()
                except Exception as e:
                    # If conversion fails, try sending original bytes as fallback? 
                    # Or just log error. Let's return error to be safe.
                    return f"Error procesando imagen para Ollama: {str(e)}"
            
            prompt = """
            Analiza este ticket (puede estar en cualquier idioma, borroso, con sombras, arrugado).
            Intenta EXTRACTAR TODOS LOS DATOS VISIBLES.
            No rechaces ninguna imagen. Si ves texto, extráelo.
            Extrae: Comercio, Fecha (DD/MM/YYYY), Total, IVA %, Cuota IVA, Categoría, Artículos (ignora basura).
            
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
                    'num_predict': 4096 # Increase token limit to prevent truncation (Monst -> Monster)
                }
            )
            
            return response['message']['content']
            
        except Exception as e:
            if "pull" in str(e):
                return f"Error: El modelo '{OLLAMA_MODEL_VISION}' no está instalado. Ejecuta 'ollama pull {OLLAMA_MODEL_VISION}' en tu terminal."
            if "Connection refused" in str(e):
                 return "Error: No se puede conectar a Ollama. Asegúrate de que la aplicación está corriendo."
            return f"Error Ollama: {str(e)}"
            
    return "Error: Proveedor desconocido"

def query_chat_assistant(prompt, context_text):
    """
    Queries the chat assistant using the selected provider.
    """
    provider = get_current_provider()
    
    # --- GEMINI ---
    if provider == "Gemini":
        try:
            full_prompt = f"""
            Actúa como un analista financiero.
            Contexto:
            {context_text}
            
            Usuario: "{prompt}"
            """
            response = client.models.generate_content(
                model=MODEL_ID,
                contents=full_prompt
            )
            return response.text
        except Exception as e:
            return f"Error Gemini: {e}"
            
    # --- OLLAMA ---
    elif provider == "Ollama":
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
             
    return "Error: Proveedor desconocido"
