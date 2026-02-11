import re
import json

def clean_text(text):
    """
    Limpia el texto de errores comunes de codificación (mojibake) y OCR errors.
    Intenta arreglar UTF-8 interpretado como Windows-1252.
    """
    if not isinstance(text, str):
        return ""
        
    # 1. Fix Mojibake (Double Encoding)
    # Si contiene caracteres típicos de UTF-8 mal interpretado (Ã, Â...)
    try:
        if 'Ã' in text or 'Â' in text:
            # Intentamos revertir la codificación Windows-1252 a UTF-8
            text = text.encode('cp1252').decode('utf-8')
    except:
        # Si falla (ej: contiene caracteres que no son CP1252), ignoramos y seguimos
        pass

    # 2. Reemplazos manuales para errores de OCR persistentes
    replacements = {
        '¡': 'i', # Common OCR error for 'i' or 'l'
        '!': 'i',
        '|': 'l',
        '@': 'a',
        '€': 'e', # Sometimes 'e' is read as euro symbol
        '1e': 'le' # Common typo
    }
    
    for char, rep in replacements.items():
        text = text.replace(char, rep)
        
    # Remove extra spaces and capitalization
    text = " ".join(text.split())
    return text.capitalize()

def parse_gemini_response(response_text):
    """
    Limpia y parsea el JSON de salida de Gemini de forma robusta.
    """
    # 1. Asegurarnos de que recibimos un string
    text = str(response_text)

    try:
        # 2. Limpieza inicial de Markdown
        text = re.sub(r'```json|```', '', text).strip()
        
        # 3. EXTRAER JSON (Sin usar índices manuales problemáticos)
        # Buscamos todo lo que esté entre la primera { y la última }
        match = re.search(r'\{.*\}', text, re.DOTALL)
        
        if match:
            clean_json = match.group(0)
        else:
            # Si no hay llaves, devolvemos el error controlado
            raise ValueError("No se detectó estructura JSON")

        data = json.loads(clean_json)
        
        # 4. Normalización de campos numéricos
        # Creamos una lista de campos para no repetir código
        fields = ['total', 'base', 'iva_percent', 'cuota_iva']
        
        for field in fields:
            val = data.get(field, 0.0)
            if val is not None:
                try:
                    # Gestionamos si viene como string con comas (ej: "19,99")
                    if isinstance(val, str):
                        val = val.replace(',', '.')
                    data[field] = float(val)
                except (ValueError, TypeError):
                    data[field] = 0.0
            else:
                data[field] = 0.0
                
            
        # 5. Normalización de Categoría (Fix "Aliment¡a" -> "Alimentación")
        valid_categories = ["Alimentación", "Salud", "Transporte", "Ocio", "Hogar", "Tecnología", "Ropa", "Otros"]
        
        raw_cat = data.get("categoria", "Otros")
        if not isinstance(raw_cat, str):
            raw_cat = "Otros"
            
        # Limpieza básica
        clean_cat = raw_cat.strip().capitalize()
        
        # Mapeo directo de errores comunes
        corrections = {
            "Alimentacion": "Alimentación",
            "Aliment¡a": "Alimentación",
            "AlimentaciÃ³n": "Alimentación",
            "Alimenta": "Alimentación", # Fix truncated category
            "Tecnologia": "Tecnología",
            "Tecnolog¡a": "Tecnología"
        }
        
        if clean_cat in corrections:
            clean_cat = corrections[clean_cat]
            
        # Validación final vs lista
        if clean_cat in valid_categories:
            data["categoria"] = clean_cat
        else:
             # Si no coincide exacto, intentamos "contains"
             found = False
             for valid in valid_categories:
                 # Check if "Aliment" is in "Alimentacion" or vice versa logic
                 # Check 4 first chars
                 if valid[:5].lower() == clean_cat[:5].lower():
                     data["categoria"] = valid
                     found = True
                     break
             
             if not found:
                 data["categoria"] = "Otros"

        # 6. Garantizar campo fecha
        if "fecha" not in data or not data["fecha"]:
            data["fecha"] = None
            
        # 7. Limpieza de Items (Fix "M¡onitor")
        if "items" in data and isinstance(data["items"], list):
            for item in data["items"]:
                # Ensure item is a dict before accessing "producto"
                if isinstance(item, dict) and "producto" in item:
                    item["producto"] = clean_text(item["producto"])
            
        return data

    except Exception as e:
        # En caso de error, devolvemos un diccionario con la estructura esperada por el DataFrame
        return {
            "comercio": "Error de lectura",
            "fecha": None,
            "total": 0.0,
            "base": 0.0,
            "iva_percent": 0.0, 
            "cuota_iva": 0.0,
            "categoria": "Otros",
            "raw_error": str(e)
        }