from google import genai

# Tu API Key sigue siendo válida para la versión 1.5
client = genai.Client(api_key="AIzaSyByilodUX29P_ZbIQY0b0jDdJoAvXsessI")

# CAMBIO: Usamos gemini-1.5-flash para tener más margen de cuota
MODEL_ID = 'gemini-1.5-flash'

# --- OLLAMA CONFIGURATION (Local AI) ---
OLLAMA_BASE_URL = "http://localhost:11434"
# Models to use (User must 'ollama pull' these)
OLLAMA_MODEL_VISION = "llama3.2-vision" # For receipts/images
OLLAMA_MODEL_CHAT = "llama3.2"          # For chat assistant

# 2. Configuración de Email (Lo que te pedía el aviso "CRITICAL SETUP")
# 2. Configuración de Email (Lo que te pedía el aviso "CRITICAL SETUP")
TARGET_EMAIL = "jesusalejandro.martinez.gonzalez@zabalburu.org"
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587

SENDER_EMAIL = "jesusalejandro.martinez.gonzalez@zabalburu.org"
SENDER_PASSWORD = "vhkq yzfz apok spvs" # Tu contraseña de aplicación de 16 letras
