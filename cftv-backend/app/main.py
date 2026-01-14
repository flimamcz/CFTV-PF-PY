
import asyncio
import os
import json
import cv2
import numpy as np
import time
import websockets
import base64
import signal
import sys
from concurrent.futures import ThreadPoolExecutor
from websockets.server import WebSocketServerProtocol

print("=" * 70)
print("🎬 CCTV BACKEND - 15 FPS OTIMIZADO")
print("=" * 70)

# Configurações de performance
CONFIG = {
    "target_fps": 25,           # Frames por segundo
    "frame_width": 640,         # Largura do frame
    "frame_height": 360,        # Altura do frame (16:9)
    "jpeg_quality": 50,         # Qualidade JPEG (1-100)
    "buffer_size": 1,           # Buffer de captura
    "max_clients_per_cam": 10,  # Máximo de clientes por câmera
    "connection_timeout": 30,   # Timeout em segundos
}

# ============ CÂMERAS ============
CAMERAS = {
    "cam1": {
        "name": "INTELBRAS 01",
        "rtsp": "rtsp://admin:ntim4ster@10.82.7.237:554/cam/realmonitor?channel=1&subtype=1",
        "priority": 1  # 1=alta, 2=média, 3=baixa
    },
    "cam2": {
        "name": "INTELBRAS 02", 
        "rtsp": "rtsp://admin:ntim4ster@10.82.7.222:554/cam/realmonitor?channel=1&subtype=1",
        "priority": 1
    },
    "cam3": {
        "name": "INTELBRAS 03",
        "rtsp": "rtsp://admin:ntim4ster@10.82.7.214:554/cam/realmonitor?channel=1&subtype=1",
        "priority": 1
    },
    "cam4": {
        "name": "INTELBRAS 04",
        "rtsp": "rtsp://admin:ntim4ster@10.82.7.228:554/cam/realmonitor?channel=1&subtype=1",
        "priority": 2
    },
    "cam5": {
        "name": "INTELBRAS 05",
        "rtsp": "rtsp://admin:ntim4ster@10.82.5.186:554/cam/realmonitor?channel=1&subtype=1",
        "priority": 2
    },
    "cam6": {
        "name": "INTELBRAS 06",
        "rtsp": "rtsp://admin:ntim4ster@10.82.7.234:554/cam/realmonitor?channel=1&subtype=1",
        "priority": 2
    },
    "cam7": {
        "name": "INTELBRAS 07",
        "rtsp": "rtsp://admin:ntim4ster@10.82.7.234:554/cam/realmonitor?channel=1&subtype=1",
        "priority": 2
    },
    "cam8": {
        "name": "INTELBRAS 08",
        "rtsp": "rtsp://admin:ntim4ster@10.82.7.234:554/cam/realmonitor?channel=1&subtype=1",
        "priority": 2
    },
    "cam9": {
        "name": "INTELBRAS 09",
        "rtsp": "rtsp://admin:ntim4ster@10.82.7.234:554/cam/realmonitor?channel=1&subtype=1",
        "priority": 2
    },
    "cam10": {
        "name": "INTELBRAS 10",
        "rtsp": "rtsp://admin:ntim4ster@10.82.5.186:554/cam/realmonitor?channel=1&subtype=1",
        "priority": 2
    },
    "cam11": {
        "name": "INTELBRAS 11",
        "rtsp": "rtsp://admin:ntim4ster@10.82.5.186:554/cam/realmonitor?channel=1&subtype=1",
        "priority": 2
    },
    "cam12": {
        "name": "INTELBRAS 12",
        "rtsp": "rtsp://admin:ntim4ster@10.82.5.186:554/cam/realmonitor?channel=1&subtype=1",
        "priority": 2
    },
    "cam13": {
        "name": "INTELBRAS 13",
        "rtsp": "rtsp://admin:ntim4ster@10.82.5.186:554/cam/realmonitor?channel=1&subtype=1",
        "priority": 2
    },
    "cam14": {
        "name": "INTELBRAS 14",
        "rtsp": "rtsp://admin:ntim4ster@10.82.5.214:554/cam/realmonitor?channel=1&subtype=1",
        "priority": 2
    },
    "cam15": {
        "name": "INTELBRAS 15",
        "rtsp": "rtsp://admin:ntim4ster@10.82.5.237:554/cam/realmonitor?channel=1&subtype=1",
        "priority": 2
    },
}

# Executor para operações bloqueantes
executor = ThreadPoolExecutor(max_workers=10)

class CameraStream:
    def __init__(self, camera_id, rtsp_url, name, priority=2):
        self.camera_id = camera_id
        self.rtsp_url = rtsp_url
        self.name = name
        self.priority = priority
        self.cap = None
        self.clients = set()
        self.last_frame_base64 = None
        self.is_running = False
        self.frame_count = 0
        self.fps = 0
        self.last_fps_time = time.time()
        self.last_fps_count = 0
        
        # Ajustar FPS baseado na prioridade
        if priority == 1:
            self.target_fps = CONFIG["target_fps"]  # 15 FPS
        elif priority == 2:
            self.target_fps = CONFIG["target_fps"] - 3  # 12 FPS
        else:
            self.target_fps = CONFIG["target_fps"] - 5  # 10 FPS
            
        self.frame_interval = 1.0 / self.target_fps
        print(f"[{camera_id}] Criada: {name} | Prioridade: {priority} | FPS alvo: {self.target_fps}")
    
    async def start(self):
        if self.is_running:
            return True
        
        try:
            # Configurações otimizadas para RTSP
            
            os.environ['OPENCV_FFMPEG_READ_ATTEMPTS'] = '100'
            os.environ['OPENCV_FFMPEG_READ_TIMEOUT'] = '60000'  # 60 segundos
            self.cap = cv2.VideoCapture(self.rtsp_url)
            
            # Tentar usar backend FFMPEG se disponível
            if hasattr(cv2, 'CAP_FFMPEG'):
                self.cap = cv2.VideoCapture(self.rtsp_url, cv2.CAP_FFMPEG)
            
            # Configurações de performance
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, CONFIG["buffer_size"])
            self.cap.set(cv2.CAP_PROP_FPS, self.target_fps)
            
            # Tentar obter primeiro frame
            start_time = time.time()
            while time.time() - start_time < 10:  # 10 segundos de timeout
                ret, frame = await self._read_frame_async()
                if ret:
                    self.is_running = True
                    print(f"[{self.camera_id}] ✅ Conectado | FPS: {self.target_fps}")
                    
                    # Iniciar loop de captura
                    asyncio.create_task(self._capture_loop())
                    return True
                await asyncio.sleep(1)
            
            print(f"[{self.camera_id}] ❌ Timeout na conexão")
            if self.cap:
                self.cap.release()
            return False
            
        except Exception as e:
            print(f"[{self.camera_id}] ❌ Erro ao conectar: {e}")
            return False
    
    async def _read_frame_async(self):
        """Lê frame de forma assíncrona"""
        loop = asyncio.get_event_loop()
        try:
            ret, frame = await loop.run_in_executor(executor, self.cap.read)
            return ret, frame
        except:
            return False, None
    
    async def _capture_loop(self):
        """Loop principal de captura otimizado"""
        last_frame_time = time.time()
        frame_times = []
        consecutive_failures = 0
        
        while self.is_running:
            try:
                # Controlar timing para FPS constante
                current_time = time.time()
                elapsed = current_time - last_frame_time
                
                if elapsed < self.frame_interval:
                    await asyncio.sleep(self.frame_interval - elapsed)
                
                # Ler frame
                if self.cap is None:
                    await self._reconnect()
                    continue
                
                ret, frame = await self._read_frame_async()
                
                if not ret:
                    consecutive_failures += 1
                    if consecutive_failures > 3:
                        print(f"[{self.camera_id}] ⚠️  Reconectando...")
                        await self._reconnect()
                        consecutive_failures = 0
                    await asyncio.sleep(1)
                    continue
                
                consecutive_failures = 0
                
                # Processar frame em thread separada
                frame_base64 = await self._process_frame_async(frame)
                
                if frame_base64:
                    self.last_frame_base64 = frame_base64
                    self.frame_count += 1
                    self.last_fps_count += 1
                    
                    # Enviar para clientes
                    if self.clients:
                        await self._send_to_clients(frame_base64)
                    
                    # Calcular FPS real a cada segundo
                    now = time.time()
                    if now - self.last_fps_time >= 1.0:
                        self.fps = self.last_fps_count
                        self.last_fps_count = 0
                        self.last_fps_time = now
                        
                        # Log de performance a cada 10 segundos
                        if self.frame_count % (self.target_fps * 10) == 0:
                            print(f"[{self.camera_id}] 📊 FPS: {self.fps}/{self.target_fps} | Clientes: {len(self.clients)}")
                
                # Calcular tempo para próximo frame
                last_frame_time = time.time()
                frame_times.append(last_frame_time)
                
                # Manter apenas últimos 60 tempos
                if len(frame_times) > 60:
                    frame_times.pop(0)
                
            except Exception as e:
                print(f"[{self.camera_id}] ❌ Erro no loop: {e}")
                await asyncio.sleep(2)
    
    async def _process_frame_async(self, frame):
        """Processa frame em thread separada"""
        loop = asyncio.get_event_loop()
        try:
            return await loop.run_in_executor(executor, self._process_frame_sync, frame)
        except Exception as e:
            print(f"[{self.camera_id}] ❌ Erro ao processar frame: {e}")
            return None
    
    def _process_frame_sync(self, frame):
        """Processa frame de forma síncrona"""
        # Redimensionar
        frame_resized = cv2.resize(frame, 
                                  (CONFIG["frame_width"], CONFIG["frame_height"]))
        
        # Aplicar leve melhoria de contraste (opcional)
        # frame_resized = cv2.convertScaleAbs(frame_resized, alpha=1.1, beta=10)
        
        # Codificar JPEG
        encode_params = [
            int(cv2.IMWRITE_JPEG_QUALITY), 
            CONFIG["jpeg_quality"]
        ]
        
        _, buffer = cv2.imencode('.jpg', frame_resized, encode_params)
        
        # Converter para base64
        return base64.b64encode(buffer).decode('utf-8')
    
    async def _reconnect(self):
        """Tenta reconectar"""
        if self.cap:
            self.cap.release()
        
        try:
            self.cap = cv2.VideoCapture(self.rtsp_url)
            await asyncio.sleep(2)
            
            # Testar conexão
            ret, _ = await self._read_frame_async()
            if ret:
                print(f"[{self.camera_id}] ✅ Reconectado")
                return True
        except Exception as e:
            print(f"[{self.camera_id}] ❌ Falha na reconexão: {e}")
        
        return False
    
    async def _send_to_clients(self, frame_base64):
        """Envia frame para todos os clientes"""
        if not self.clients:
            return
        
        # Criar mensagem uma vez
        message = json.dumps({
            "type": "frame",
            "cameraId": self.camera_id,
            "frame": frame_base64,
            "timestamp": time.time(),
            "frameCount": self.frame_count,
            "fps": self.fps
        })
        
        # Enviar para cada cliente
        dead_clients = []
        for ws in self.clients:
            try:
                await ws.send(message)
            except:
                dead_clients.append(ws)
        
        # Remover clientes desconectados
        for ws in dead_clients:
            self.remove_client(ws)
    
    def add_client(self, websocket):
        """Adiciona novo cliente"""
        if len(self.clients) >= CONFIG["max_clients_per_cam"]:
            print(f"[{self.camera_id}] ⚠️  Limite de clientes atingido")
            return False
        
        self.clients.add(websocket)
        print(f"[{self.camera_id}] 👤 Cliente conectado ({len(self.clients)}/{CONFIG['max_clients_per_cam']})")
        
        # Enviar último frame se existir
        if self.last_frame_base64:
            asyncio.create_task(self._send_immediate_frame(websocket))
        
        return True
    
    async def _send_immediate_frame(self, websocket):
        """Envia frame imediato para novo cliente"""
        try:
            message = json.dumps({
                "type": "frame",
                "cameraId": self.camera_id,
                "frame": self.last_frame_base64,
                "timestamp": time.time(),
                "frameCount": self.frame_count,
                "fps": self.fps
            })
            await websocket.send(message)
        except:
            self.remove_client(websocket)
    
    def remove_client(self, websocket):
        """Remove cliente"""
        if websocket in self.clients:
            self.clients.remove(websocket)
            print(f"[{self.camera_id}] 👋 Cliente removido ({len(self.clients)} restantes)")
    
    def stop(self):
        """Para o stream"""
        self.is_running = False
        if self.cap:
            self.cap.release()
        self.clients.clear()
        print(f"[{self.camera_id}] 🛑 Stream parado | Total frames: {self.frame_count}")

class CCTVBackend:
    def __init__(self):
        self.streams = {}
        self.client_subscriptions = {}
        self.ws_server = None
        
        # Criar streams com prioridades
        for cam_id, config in CAMERAS.items():
            self.streams[cam_id] = CameraStream(
                camera_id=cam_id,
                rtsp_url=config["rtsp"],
                name=config["name"],
                priority=config.get("priority", 2)
            )
    
    async def handle_connection(self, websocket: WebSocketServerProtocol):
        """Manipula conexão WebSocket"""
        client_id = f"{websocket.remote_address[0]}:{websocket.remote_address[1]}"
        
        print(f"📡 Novo cliente: {client_id}")
        self.client_subscriptions[client_id] = set()
        
        try:
            # Enviar configurações iniciais
            await websocket.send(json.dumps({
                "type": "welcome",
                "message": f"Conectado | FPS alvo: {CONFIG['target_fps']}",
                "timestamp": time.time(),
                "config": CONFIG,
                "cameras": [
                    {
                        "id": cam_id, 
                        "name": stream.name,
                        "priority": stream.priority,
                        "fps": stream.target_fps,
                        "online": stream.is_running,
                        "clients": len(stream.clients)
                    }
                    for cam_id, stream in self.streams.items()
                ]
            }))
            
            # Loop de mensagens
            async for message in websocket:
                await self._handle_message(client_id, websocket, message)
                
        except websockets.exceptions.ConnectionClosed:
            print(f"📡 Cliente desconectado: {client_id}")
        finally:
            await self._cleanup_client(client_id, websocket)
    
    async def _cleanup_client(self, client_id, websocket):
        """Limpa recursos do cliente"""
        if client_id in self.client_subscriptions:
            for cam_id in self.client_subscriptions[client_id]:
                if cam_id in self.streams:
                    self.streams[cam_id].remove_client(websocket)
            del self.client_subscriptions[client_id]
    
    async def _handle_message(self, client_id, websocket, message):
        """Processa mensagens"""
        try:
            data = json.loads(message)
            action = data.get("action")
            camera_id = data.get("cameraId")
            
            if action == "subscribe" and camera_id:
                await self._handle_subscribe(client_id, websocket, camera_id)
            elif action == "unsubscribe" and camera_id:
                await self._handle_unsubscribe(client_id, websocket, camera_id)
            elif action == "ping":
                await websocket.send(json.dumps({
                    "type": "pong",
                    "timestamp": time.time()
                }))
            elif action == "get_stats":
                await self._send_stats(websocket)
                
        except json.JSONDecodeError:
            print(f"❌ JSON inválido de {client_id}")
    
    async def _handle_subscribe(self, client_id, websocket, camera_id):
        """Inscreve cliente"""
        if camera_id not in self.streams:
            await websocket.send(json.dumps({
                "type": "error",
                "message": f"Câmera {camera_id} não existe"
            }))
            return
        
        stream = self.streams[camera_id]
        
        # Iniciar stream se necessário
        if not stream.is_running:
            success = await stream.start()
            if not success:
                await websocket.send(json.dumps({
                    "type": "error", 
                    "message": f"Falha na câmera {camera_id}"
                }))
                return
        
        # Adicionar cliente
        if stream.add_client(websocket):
            self.client_subscriptions[client_id].add(camera_id)
            
            await websocket.send(json.dumps({
                "type": "subscribed",
                "cameraId": camera_id,
                "cameraName": stream.name,
                "fps": stream.target_fps,
                "timestamp": time.time()
            }))
        else:
            await websocket.send(json.dumps({
                "type": "error",
                "message": f"Limite de clientes na câmera {camera_id}"
            }))
    
    async def _handle_unsubscribe(self, client_id, websocket, camera_id):
        """Desinscreve cliente"""
        if camera_id in self.streams:
            self.streams[camera_id].remove_client(websocket)
        
        if client_id in self.client_subscriptions:
            self.client_subscriptions[client_id].discard(camera_id)
        
        await websocket.send(json.dumps({
            "type": "unsubscribed",
            "cameraId": camera_id,
            "timestamp": time.time()
        }))
    
    async def _send_stats(self, websocket):
        """Envia estatísticas"""
        try:
            stats = {
                "type": "stats",
                "totalConnections": len(self.client_subscriptions),
                "activeCameras": len([s for s in self.streams.values() if s.is_running]),
                "totalFrames": sum(s.frame_count for s in self.streams.values()),
                "timestamp": time.time(),
                "performance": {
                    cam_id: {
                        "fps": stream.fps,
                        "target_fps": stream.target_fps,
                        "clients": len(stream.clients)
                    }
                    for cam_id, stream in self.streams.items()
                }
            }
            await websocket.send(json.dumps(stats))
        except:
            pass
    
    async def start_websocket(self, host="0.0.0.0", port=9001):
        """Inicia servidor"""
        print(f"🚀 Iniciando WebSocket em {host}:{port}")
        print(f"🎯 Configuração: {CONFIG['target_fps']} FPS | {CONFIG['frame_width']}x{CONFIG['frame_height']}")
        
        self.ws_server = await websockets.serve(
            self.handle_connection,
            host,
            port,
            ping_interval=20,
            ping_timeout=40
        )
        
        print(f"✅ Servidor rodando em ws://{host}:{port}")
        print("\n📋 Câmeras configuradas:")
        for cam_id, stream in self.streams.items():
            print(f"   📹 {cam_id}: {stream.name} | FPS: {stream.target_fps} | Prioridade: {stream.priority}")
        print("\n🔄 Aguardando conexões...")
    
    async def stop(self):
        """Para tudo"""
        print("🧹 Encerrando...")
        for stream in self.streams.values():
            stream.stop()
        if self.ws_server:
            self.ws_server.close()
            await self.ws_server.wait_closed()
        executor.shutdown(wait=True)
        print("👋 Sistema encerrado")

async def main():
    backend = CCTVBackend()
    
    try:
        await backend.start_websocket("0.0.0.0", 9001)
        await asyncio.Future()
    except KeyboardInterrupt:
        print("\n🛑 Interrompido pelo usuário")
    finally:
        await backend.stop()

if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    
    print("\n" + "="*70)
    print("🎬 CCTV BACKEND - 15 FPS OTIMIZADO")
    print("="*70)
    
    asyncio.run(main())