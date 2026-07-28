import cv2
from ultralytics import YOLO
import requests
import time
from datetime import datetime
import os
import threading

# ==========================================
# 1. CONFIGURACIÓN DE TELEGRAM Y VARIABLES
# ==========================================
TOKEN = "8585730567:AAF0etlvCcjP8tbwYSACjcGdZKyeIOEN5ww"
CHAT_ID = "6653069468"

last_alert_time = 0
COOLDOWN_RECURRENT = 10    

# ==========================================
# 2. CARGAR MODELO YOLO11
# ==========================================
model = YOLO("yolo11n.pt")

# ==========================================
# 3. CONFIGURACIÓN DE VIDEO (CÁMARA TRASERA)
# ==========================================
source = 0  
cap = cv2.VideoCapture(source)

cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

class VideoStreamBuffer:
    def __init__(self, capture):
        self.cap = capture
        self.ret, self.frame = self.cap.read()
        self.running = True
        self.lock = threading.Lock()
        
        self.thread = threading.Thread(target=self.update, daemon=True)
        self.thread.start()

    def update(self):
        while self.running:
            ret, frame = self.cap.read()
            if ret:
                with self.lock:
                    self.ret = ret
                    self.frame = frame

    def read(self):
        with self.lock:
            return self.ret, self.frame.copy() if self.frame is not None else None

    def stop(self):
        self.running = False
        self.thread.join()

video_stream = VideoStreamBuffer(cap)
time.sleep(1.0)

ret_prueba, frame_prueba = video_stream.read()
h_real, w_real = frame_prueba.shape[:2] if ret_prueba else (480, 640)

# ==========================================
# 4. DEFINICIÓN DE LÍNEAS Y ZONAS VERTICALES
# ==========================================
LINEA_ZONA_ROJA_X = int(w_real * 0.35)      
LINEA_ZONA_PRECAUCION_X = int(w_real * 0.70)

def enviar_alerta_asincrona(imagen_path, mensaje):
    def tarea():
        url = f"https://api.telegram.org/bot{TOKEN}/sendPhoto"
        try:
            with open(imagen_path, "rb") as photo_file:
                payload = {
                    "chat_id": CHAT_ID,
                    "caption": mensaje,
                    "parse_mode": "Markdown"
                }
                files = {"photo": photo_file}
                requests.post(url, data=payload, files=files)
        except Exception as e:
            print(f"[ERROR] Telegram: {e}")
        finally:
            if os.path.exists(imagen_path):
                os.remove(imagen_path)

    threading.Thread(target=tarea, daemon=True).start()

print("[INFO] Sistema SentinelFAC iniciado con diseño ejecutivo y estilizado...")

frame_count = 0
results = None

while True:
    ret, frame = video_stream.read()
    if not ret or frame is None:
        time.sleep(0.01)
        continue

    frame_count += 1
    
    if frame_count % 3 == 0:
        small_frame = cv2.resize(frame, (320, 240))
        results = model(small_frame, classes=[0], verbose=False)

    intrusion_detectada = False
    estado_texto = "ZONA SEGURA"
    color_estado = (0, 255, 0) # Verde

    if results is not None:
        for r in results:
            boxes = r.boxes
            for box in boxes:
                x1_s, y1_s, x2_s, y2_s = map(int, box.xyxy[0])
                scale_x = w_real / 320
                scale_y = h_real / 240
                
                x1 = int(x1_s * scale_x)
                y1 = int(y1_s * scale_y)
                x2 = int(x2_s * scale_x)
                y2 = int(y2_s * scale_y)
                
                conf = float(box.conf[0])
                
                if conf > 0.5:
                    center_x = int((x1 + x2) / 2)
                    
                    if center_x <= LINEA_ZONA_ROJA_X:
                        estado_texto = "¡INTRUSION EN MALLA (CRITICA)!"
                        color_estado = (0, 0, 255) # Rojo
                        intrusion_detectada = True
                    elif LINEA_ZONA_ROJA_X < center_x <= LINEA_ZONA_PRECAUCION_X:
                        estado_texto = "ZONA PRECAUCION"
                        color_estado = (0, 165, 255) # Naranja
                    else:
                        estado_texto = "ZONA SEGURA"
                        color_estado = (0, 255, 0) # Verde

                    # Rectángulo elegante estilo minimalista corporativo
                    cv2.rectangle(frame, (x1, y1), (x2, y2), color_estado, 1)
                    
                    # Etiqueta finamente estructurada con Nombre ("Persona") y Porcentaje de Confianza exacto
                    etiqueta_texto = f"Persona [{conf * 100:.1f}%]"
                    
                    # Fondo semitransparente / caja compacta para la etiqueta para darle un acabado fino y profesional
                    (text_w, text_h), baseline = cv2.getTextSize(etiqueta_texto, cv2.FONT_HERSHEY_DUPLEX, 0.5, 1)
                    cv2.rectangle(frame, (x1, y1 - text_h - 10), (x1 + text_w + 10, y1), color_estado, -1)
                    
                    # Texto en alta definición tipo interfaz moderna (DUPLEX)
                    cv2.putText(frame, etiqueta_texto, (x1 + 5, y1 - 6), cv2.FONT_HERSHEY_DUPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)

    # GESTIÓN DE ALERTAS A TELEGRAM
    tiempo_actual = time.time()
    if intrusion_detectada:
        if tiempo_actual - last_alert_time >= COOLDOWN_RECURRENT:
            timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
            evidencia_path = f"alert_{timestamp_str}.jpg"
            cv2.imwrite(evidencia_path, frame)
            
            mensaje_alerta = (
                f"🚨 *ALERTA PERIMETRAL - SENTINEL FAC* 🚨\n\n"
                f"⚠️ *Estado:* Intrusión detectada en zona crítica (Malla).\n"
                f"🕒 *Hora:* `{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`"
            )
            enviar_alerta_asincrona(evidencia_path, mensaje_alerta)
            last_alert_time = tiempo_actual

    # ==========================================
    # 5. RENDERIZADO VISIBLE Y HUD ESTILIZADO
    # ==========================================
    cv2.line(frame, (LINEA_ZONA_ROJA_X, 0), (LINEA_ZONA_ROJA_X, h_real), (0, 0, 255), 2)
    cv2.putText(frame, "CRITICA", (LINEA_ZONA_ROJA_X - 90, 35), cv2.FONT_HERSHEY_DUPLEX, 0.5, (0, 0, 255), 1, cv2.LINE_AA)

    cv2.line(frame, (LINEA_ZONA_PRECAUCION_X, 0), (LINEA_ZONA_PRECAUCION_X, h_real), (0, 165, 255), 2)
    cv2.putText(frame, "PRECAUCION", (LINEA_ZONA_ROJA_X + 20, 35), cv2.FONT_HERSHEY_DUPLEX, 0.5, (0, 165, 255), 1, cv2.LINE_AA)
    cv2.putText(frame, "SEGURA", (LINEA_ZONA_PRECAUCION_X + 20, 35), cv2.FONT_HERSHEY_DUPLEX, 0.5, (0, 255, 0), 1, cv2.LINE_AA)

    # Panel superior con tipografía limpia tipo sistema de alta gama
    cv2.putText(frame, f"ESTADO: {estado_texto}", (20, 75), cv2.FONT_HERSHEY_DUPLEX, 0.6, color_estado, 1, cv2.LINE_AA)

    cv2.imshow("SentinelFAC - Monitoreo Perimetral HUD", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

video_stream.stop()
cap.release()
cv2.destroyAllWindows()

