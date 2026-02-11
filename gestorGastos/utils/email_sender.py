import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email.mime.text import MIMEText
from email import encoders
import os
from config.settings import TARGET_EMAIL, SMTP_SERVER, SMTP_PORT, SENDER_EMAIL, SENDER_PASSWORD

def send_email_with_excel(file_path):
    """
    Envía el archivo Excel especificado por file_path al destinatario configurado.
    """
    if not os.path.exists(file_path):
        return "Error: El archivo Excel no existe."
        
    try:
        # 1. Configurar mensaje
        msg = MIMEMultipart()
        msg['From'] = SENDER_EMAIL
        msg['To'] = TARGET_EMAIL
        msg['Subject'] = "Reporte de Gastos - Excel Generado"
        
        body = "Adjunto encontrarás el archivo Excel con los tickets procesados recientemente."
        msg.attach(MIMEText(body, 'plain'))
        
        # 2. Adjuntar archivo
        filename = os.path.basename(file_path)
        with open(file_path, "rb") as attachment:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(attachment.read())
        
        encoders.encode_base64(part)
        part.add_header(
            "Content-Disposition",
            f"attachment; filename= {filename}",
        )
        msg.attach(part)
        
        # 3. Conectar al servidor SMTP
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls() # Seguridad
        server.login(SENDER_EMAIL, SENDER_PASSWORD)
        
        # 4. Enviar
        text = msg.as_string()
        server.sendmail(SENDER_EMAIL, TARGET_EMAIL, text)
        server.quit()
        
        return True # Éxito
        
    except Exception as e:
        return f"Error enviando correo: {str(e)}"
