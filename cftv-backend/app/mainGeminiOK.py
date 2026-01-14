import asyncio
import os
import json
import cv2
import numpy as np
import time
import websockets
import base64
import signal
import logging
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from websockets.server import WebSocketServerProtocol
from typing import Dict, Set, Optional

# ==============================================================================
# CONFIGURAÇÕES DE PERFORMANCE E LOGGING
# ==============================================================================
logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(levelname)s | %(message)s')
logger = logging.getLogger("CCTV_PRO")

# Força o OpenCV a usar TCP para evitar artefatos de rede UDP
os.environ['OPENCV_FFMPEG_CAPTURE_OPTIONS'] = 'rtsp_transport;tcp'

CONFIG = {
    "target_fps": 25,
    "frame_width": 320,   # Proporção 16:9 corrigida (320x180)
    "frame_height": 180,  
    "jpeg_quality": 30,   # Equilíbrio entre banda e nitidez
    "max_clients_per_cam": 15,
    "ws_host": "0.0.0.0",
    "ws_port": 9001
}

# Pool de processos para codificação JPEG (CPU-BOUND)
# Isso permite que o Python use múltiplos núcleos de verdade.
process_pool = ProcessPoolExecutor(max_workers=min(os.cpu_count(), 10))

# ==============================================================================
# FUNÇÃO SÍNCRONA DE PROCESSAMENTO (EXECUTADA NO PROCESS POOL)
# ==============================================================================
def _encode_frame_process(frame: np.ndarray) -> Optional[str]:
    try:
        # Redimensionamento e compressão em um processo isolado
        resized = cv2.resize(frame, (CONFIG["frame_width"], CONFIG["frame_height"]))
        encode_params = [int(cv2.IMWRITE_JPEG_QUALITY), CONFIG["jpeg_quality"]]
        _, buffer = cv2.imencode('.jpg', resized, encode_params)
        return base64.b64encode(buffer).decode('utf-8')
    except Exception:
        return None

# ==============================================================================
# GESTÃO DE STREAM DE CÂMERA
# ==============================================================================
class CameraStream:
    def __init__(self, cam_id, rtsp_url, name, priority):
        self.cam_id = cam_id
        self.rtsp_url = rtsp_url
        self.name = name
        self.priority = priority
        
        self.cap: Optional[cv2.VideoCapture] = None
        self.clients: Set[WebSocketServerProtocol] = set()
        self.is_running = False
        
        # FPS dinâmico baseado na prioridade
        self.target_fps = CONFIG["target_fps"] if priority == 1 else 15
        self.frame_interval = 1.0 / self.target_fps
        
        # Métricas de performance
        self.fps_history = deque(maxlen=20)
        self.last_encoded_frame = ""

    async def start(self):
        if self.is_running: return True
        
        logger.info(f"Tentando conectar: {self.name} ({self.cam_id})")
        self.cap = cv2.VideoCapture(self.rtsp_url, cv2.CAP_FFMPEG)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1) # Buffer mínimo para latência zero
        
        # Verifica se abriu
        loop = asyncio.get_running_loop()
        ret, _ = await loop.run_in_executor(None, self.cap.read)
        
        if ret:
            self.is_running = True
            asyncio.create_task(self._capture_loop())
            return True
        return False

    async def _capture_loop(self):
        loop = asyncio.get_running_loop()
        
        while self.is_running:
            start_time = time.perf_counter()
            
            # 1. Captura (Thread do Loop de Eventos)
            ret, frame = await loop.run_in_executor(None, self.cap.read)
            
            if not ret:
                logger.warning(f"Câmera {self.cam_id} desconectada. Tentando reconectar...")
                await self._reconnect()
                continue

            # 2. Processamento (Process Pool - Ignora o GIL)
            encoded_b64 = await loop.run_in_executor(process_pool, _encode_frame_process, frame)
            
            if encoded_b64:
                self.last_encoded_frame = encoded_b64
                self.fps_history.append(time.time())
                
                # 3. Broadcast (Non-blocking)
                if self.clients:
                    await self._broadcast(encoded_b64)

            # 4. Controle de FPS Preciso
            execution_time = time.perf_counter() - start_time
            await asyncio.sleep(max(0, self.frame_interval - execution_time))

    async def _broadcast(self, b64_frame):
        # Calcula FPS real
        fps_real = len(self.fps_history) / (self.fps_history[-1] - self.fps_history[0]) if len(self.fps_history) > 1 else 0
        
        message = json.dumps({
            "type": "frame",
            "cameraId": self.cam_id,
            "frame": b64_frame,
            "fps": round(fps_real, 1)
        })

        # Envio simultâneo: um cliente lento não atrasa os outros
        if self.clients:
            # Criamos tarefas para todos os envios
            tasks = [asyncio.create_task(client.send(message)) for client in self.clients]
            # Esperamos no máximo 50ms para cada envio. Se demorar mais, o cliente está com lag.
            done, pending = await asyncio.wait(tasks, timeout=0.05)
            
            # Cancela tarefas de clientes travados para não vazar memória
            for task in pending:
                task.cancel()

    async def _reconnect(self):
        if self.cap: self.cap.release()
        await asyncio.sleep(5)
        self.cap = cv2.VideoCapture(self.rtsp_url, cv2.CAP_FFMPEG)

    def stop(self):
        self.is_running = False
        if self.cap: self.cap.release()

# ==============================================================================
# SERVIDOR BACKEND PRINCIPAL
# ==============================================================================
class CCTVBackend:
    def __init__(self):
        self.streams: Dict[str, CameraStream] = {}
        self._init_cameras()

    def _init_cameras(self):
        # Mapeamento completo das 15 câmeras conforme seu IP original
        cam_mapping = {
            1: "10.82.7.237", 2: "10.82.7.222", 3: "10.82.7.214", 4: "10.82.7.228",
            5: "10.82.5.186", 6: "10.82.7.234", 7: "10.82.7.234", 8: "10.82.7.234",
            9: "10.82.7.234", 10: "10.82.5.186", 11: "10.82.5.186", 12: "10.82.5.186",
            13: "10.82.5.186", 14: "10.82.5.214", 15: "10.82.5.237"
        }
        
        for i in range(1, 16):
            cam_id = f"cam{i}"
            ip = cam_mapping[i]
            rtsp = f"rtsp://admin:ntim4ster@{ip}:554/cam/realmonitor?channel=1&subtype=1"
            priority = 1 if i <= 3 else 2
            self.streams[cam_id] = CameraStream(cam_id, rtsp, f"INTELBRAS {i:02d}", priority)

    async def handle_connection(self, ws: WebSocketServerProtocol):
        client_addr = f"{ws.remote_address[0]}:{ws.remote_address[1]}"
        logger.info(f"Conexão WebSocket: {client_addr}")
        subscriptions = set()

        try:
            # Envia lista de câmeras no "Welcome"
            await ws.send(json.dumps({
                "type": "catalog",
                "cameras": [{"id": id, "name": s.name} for id, s in self.streams.items()]
            }))

            async for message in ws:
                data = json.loads(message)
                action = data.get("action")
                cam_id = data.get("cameraId")

                if action == "subscribe" and cam_id in self.streams:
                    stream = self.streams[cam_id]
                    if not stream.is_running:
                        await stream.start()
                    
                    if len(stream.clients) < CONFIG["max_clients_per_cam"]:
                        stream.clients.add(ws)
                        subscriptions.add(cam_id)
                        logger.info(f"Cliente {client_addr} -> {cam_id}")

                elif action == "unsubscribe" and cam_id in self.streams:
                    self.streams[cam_id].clients.discard(ws)
                    subscriptions.discard(cam_id)

        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            # Cleanup total ao desconectar
            for cam_id in subscriptions:
                self.streams[cam_id].clients.discard(ws)
            logger.info(f"Desconectado: {client_addr}")

    async def start(self):
        server = await websockets.serve(
            self.handle_connection, 
            CONFIG["ws_host"], 
            CONFIG["ws_port"],
            ping_interval=20,
            ping_timeout=10
        )
        logger.info(f"🚀 CCTV Backend rodando na porta {CONFIG['ws_port']}")
        await server.wait_closed()

# ==============================================================================
# EXECUÇÃO
# ==============================================================================
if __name__ == "__main__":
    # Garante que o sinal de fechar limpe os processos
    def shutdown_handler():
        logger.info("Encerrando sistema...")
        process_pool.shutdown(wait=False)
        os._exit(0)

    backend = CCTVBackend()
    loop = asyncio.get_event_loop()
    
    try:
        loop.run_until_complete(backend.start())
    except KeyboardInterrupt:
        shutdown_handler()