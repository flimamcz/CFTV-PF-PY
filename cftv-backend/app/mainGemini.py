import asyncio
import os
import cv2
import numpy as np
import time
import websockets
import struct
import json
import logging
from concurrent.futures import ProcessPoolExecutor

# Configurações para estabilidade no Windows
os.environ['OPENCV_FFMPEG_CAPTURE_OPTIONS'] = 'rtsp_transport;tcp'
logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(message)s')
logger = logging.getLogger("CCTV_SERVER")

PORT = 9001
QUALITY = 10
WIDTH, HEIGHT = 180, 50

def encode_frame(frame, quality):
    try:
        resized = cv2.resize(frame, (WIDTH, HEIGHT), interpolation=cv2.INTER_NEAREST)
        _, buffer = cv2.imencode('.jpg', resized, [cv2.IMWRITE_JPEG_QUALITY, quality])
        return buffer.tobytes()
    except: return None

class CameraStream:
    def __init__(self, cam_id, url):
        self.cam_id = cam_id
        self.url = url
        self.clients = set()
        self.is_running = False
        # Header binário: 12 bytes ID + 4 bytes sequencial
        self.header_base = struct.pack('12s', cam_id.encode('ascii'))

    async def start(self, pool):
        if self.is_running: return
        self.is_running = True
        logger.info(f"🎥 Iniciando {self.cam_id}")
        
        cap = cv2.VideoCapture(self.url, cv2.CAP_FFMPEG)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        
        loop = asyncio.get_running_loop()
        seq = 0

        try:
            while self.is_running and len(self.clients) > 0:
                ret, frame = await loop.run_in_executor(None, cap.read)
                
                # SE A CÂMERA FALHAR: Gera um frame de teste colorido para não ficar tela preta
                if not ret:
                    frame = np.zeros((HEIGHT, WIDTH, 3), np.uint8)
                    cv2.putText(frame, f"OFFLINE: {self.cam_id}", (20, 90), 
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                    await asyncio.sleep(0.5) # Reduz processamento em câmeras offline
                
                jpeg_bytes = await loop.run_in_executor(pool, encode_frame, frame, QUALITY)
                
                if jpeg_bytes:
                    seq = (seq + 1) % 0xFFFFFFFF
                    packet = self.header_base + struct.pack('I', seq) + jpeg_bytes
                    
                    if self.clients:
                        # Envio rápido para evitar gargalo
                        tasks = [asyncio.create_task(c.send(packet)) for c in self.clients if c.open]
                        if tasks: await asyncio.wait(tasks, timeout=0.03)
                
                if not ret: await asyncio.sleep(1) # Espera antes de tentar ler câmera offline de novo
        finally:
            cap.release()
            self.is_running = False
            logger.info(f"🛑 Parando {self.cam_id}")

class CCTVServer:
    def __init__(self):
        self.streams = {}
        self.pool = ProcessPoolExecutor(max_workers=min(os.cpu_count(), 8))
        
        # Mapeamento de IPs (Ajuste aqui se necessário)
        ips = {1: "10.82.7.237", 2: "10.82.7.222", 3: "10.82.7.214"}
        for i in range(1, 16):
            cam_id = f"cam{i}"
            ip = ips.get(i, "10.82.7.234")
            url = f"rtsp://admin:ntim4ster@{ip}:554/cam/realmonitor?channel=1&subtype=1"
            self.streams[cam_id] = CameraStream(cam_id, url)

    async def handler(self, ws):
        logger.info(f"👤 Novo cliente conectado: {ws.remote_address}")
        subscribed_cams = set()
        try:
            async for msg in ws:
                data = json.loads(msg)
                cid = data.get("cameraId")
                if data.get("action") == "subscribe" and cid in self.streams:
                    stream = self.streams[cid]
                    stream.clients.add(ws)
                    subscribed_cams.add(cid)
                    if not stream.is_running:
                        asyncio.create_task(stream.start(self.pool))
        except Exception as e:
            logger.error(f"Erro no socket: {e}")
        finally:
            for cid in subscribed_cams:
                self.streams[cid].clients.discard(ws)
            logger.info(f"👋 Cliente desconectado")

async def main():
    server = CCTVServer()
    async with websockets.serve(server.handler, "0.0.0.0", PORT, ping_interval=None):
        logger.info(f"🚀 Servidor rodando na porta {PORT}")
        await asyncio.Future()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass