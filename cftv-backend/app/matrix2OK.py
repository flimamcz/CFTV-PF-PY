"""
FRONTEND COMPLETO - CORRIGIDO PARA WINDOWS
Sem AssertionError no Proactor
Arquitetura: Windows-compatible
"""

import tkinter as tk
from tkinter import ttk, messagebox
import json
import threading
import queue
import base64
import time
from datetime import datetime
import asyncio
import websockets
from PIL import Image, ImageTk
import io
import sys
import traceback

# ============ CONFIGURAÇÃO WINDOWS ============
if sys.platform == 'win32':
    # Configurar asyncio para Windows
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

CONFIG = {
    'ws_url': 'ws://localhost:9001',
    'max_cameras': 9,
    'default_grid': 3,  # 3x3
    'colors': {
        'primary': '#00adb5',
        'dark': '#0a0a0f',
        'darker': '#050509',
        'light': '#eeeeee',
        'success': '#00ff88',
        'danger': '#ff4757',
        'warning': '#ffa500',
    }
}

# ============ CAMERA TILE SIMPLES ============
class SimpleCameraTile:
    def __init__(self, parent, camera_id, camera_name, cell_number):
        self.camera_id = camera_id
        self.camera_name = camera_name
        self.cell_number = cell_number
        self.parent = parent
        
        # Estado
        self.subscribed = False
        self.fps = 0
        self.last_frame_time = 0
        
        # Widget principal
        self.frame = tk.Frame(
            parent,
            bg='black',
            relief='flat',
            highlightthickness=1,
            highlightbackground='#333333'
        )
        
        # Header
        self._create_header()
        
        # Container de vídeo
        self.video_container = tk.Frame(self.frame, bg='#111111')
        self.video_container.pack(fill='both', expand=True)
        
        # Label de imagem
        self.image_label = tk.Label(
            self.video_container,
            bg='#111111'
        )
        self.image_label.pack(expand=True)
        
        # Placeholder
        self._create_placeholder()
        
        # Cache
        self.current_image = None
        
        # Mostrar placeholder
        self.show_placeholder()
    
    def _create_header(self):
        """Cria header simples"""
        header = tk.Frame(self.frame, bg='black', height=25)
        header.pack(fill='x', side='top')
        header.pack_propagate(False)
        
        # Número
        tk.Label(
            header,
            text=f"{self.cell_number}",
            bg='black',
            fg=CONFIG['colors']['primary'],
            font=('Arial', 9, 'bold'),
            padx=5
        ).pack(side='left')
        
        # Nome
        tk.Label(
            header,
            text=self.camera_name,
            bg='black',
            fg='white',
            font=('Arial', 9),
            anchor='w'
        ).pack(side='left', fill='x', expand=True, padx=5)
        
        # Status
        self.status_label = tk.Label(
            header,
            text="●",
            bg='black',
            fg='red',
            font=('Arial', 10, 'bold')
        )
        self.status_label.pack(side='right', padx=5)
    
    def _create_placeholder(self):
        """Cria placeholder"""
        self.placeholder_frame = tk.Frame(
            self.video_container,
            bg='#0a0a0f'
        )
        
        tk.Label(
            self.placeholder_frame,
            text="📷",
            font=('Arial', 24),
            bg='#0a0a0f',
            fg='#4a5568'
        ).pack(pady=(0, 10))
        
        tk.Label(
            self.placeholder_frame,
            text=f"CÂMERA {self.cell_number}",
            font=('Arial', 10, 'bold'),
            bg='#0a0a0f',
            fg='#4a5568'
        ).pack()
    
    def update_frame(self, frame_data, fps_value):
        """Atualiza frame"""
        try:
            # Decodificar
            img_bytes = base64.b64decode(frame_data)
            img = Image.open(io.BytesIO(img_bytes))
            
            # Redimensionar
            container_width = self.video_container.winfo_width()
            container_height = self.video_container.winfo_height()
            
            if container_width > 10 and container_height > 10:
                img.thumbnail((container_width, container_height))
            
            # Converter
            self.current_image = ImageTk.PhotoImage(img)
            
            # Atualizar
            self.image_label.config(image=self.current_image)
            self.placeholder_frame.place_forget()
            
            # Status
            self.fps = fps_value
            self.status_label.config(fg=CONFIG['colors']['success'])
            self.subscribed = True
            
        except Exception as e:
            print(f"[{self.camera_id}] Erro frame: {e}")
            self.show_placeholder()
    
    def show_placeholder(self):
        """Mostra placeholder"""
        self.placeholder_frame.place(relx=0.5, rely=0.5, anchor='center')
        self.status_label.config(fg='red')
        self.subscribed = False
    
    def subscribe(self):
        """Marca como inscrito"""
        self.status_label.config(fg=CONFIG['colors']['warning'])
        self.subscribed = True
    
    @property
    def widget(self):
        return self.frame

# ============ WEBSOCKET MANAGER PARA WINDOWS ============
class WindowsWebSocketManager:
    """WebSocket corrigido para Windows"""
    
    def __init__(self, message_queue):
        self.message_queue = message_queue
        self.ws = None
        self.running = False
        self.thread = None
        self.loop = None
    
    def start(self):
        """Inicia conexão"""
        if self.thread and self.thread.is_alive():
            return
        
        self.running = True
        self.thread = threading.Thread(
            target=self._windows_thread_loop,
            daemon=True
        )
        self.thread.start()
    
    def stop(self):
        """Para conexão"""
        self.running = False
        if self.loop:
            # Fechar loop de forma segura
            asyncio.run_coroutine_threadsafe(
                self._async_stop(),
                self.loop
            )
    
    async def _async_stop(self):
        """Para assincronamente"""
        if self.ws:
            await self.ws.close()
        self.loop.stop()
    
    def _windows_thread_loop(self):
        """Loop específico para Windows"""
        try:
            # Criar loop isolado
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)
            
            # Rodar até parar
            self.loop.run_until_complete(self._windows_main_loop())
            
        except Exception as e:
            print(f"[WS-Windows] Erro: {e}")
        finally:
            # Limpar
            if self.loop and not self.loop.is_closed():
                self.loop.close()
    
    async def _windows_main_loop(self):
        """Loop principal Windows"""
        while self.running:
            try:
                await self._connect_and_listen()
            except Exception as e:
                print(f"[WS] Erro conexão: {e}")
                self.message_queue.put(('error', f'Erro: {e}'))
            
            if self.running:
                await asyncio.sleep(5)  # Esperar antes de reconectar
    
    async def _connect_and_listen(self):
        """Conecta e escuta"""
        try:
            async with websockets.connect(CONFIG['ws_url']) as websocket:
                self.ws = websocket
                self.message_queue.put(('status', 'connected'))
                
                # Receber welcome
                try:
                    welcome = await websocket.recv()
                    data = json.loads(welcome)
                    self.message_queue.put(('welcome', data))
                except:
                    pass
                
                # Escutar
                async for message in websocket:
                    if not self.running:
                        break
                    
                    try:
                        data = json.loads(message)
                        self.message_queue.put(('frame', data))
                    except:
                        pass
        
        except Exception as e:
            if self.running:
                self.message_queue.put(('status', 'disconnected'))
                self.message_queue.put(('error', f'Conexão falhou: {e}'))
    
    async def send_command_async(self, command):
        """Envia comando"""
        if self.ws:
            try:
                await self.ws.send(json.dumps(command))
            except:
                pass
    
    def send_command(self, command):
        """Envia comando de thread segura"""
        if self.loop:
            asyncio.run_coroutine_threadsafe(
                self.send_command_async(command),
                self.loop
            )

# ============ MAIN APPLICATION ============
class WindowsMatrixApp:
    def __init__(self, root):
        self.root = root
        self.root.title("CFTV Matrix - Windows")
        self.root.geometry("1200x800")
        self.root.configure(bg='black')
        
        # Estado
        self.running = True
        self.connected = False
        self.grid_size = 3
        self.camera_tiles = {}
        
        # Sistema de mensagens
        self.message_queue = queue.Queue()
        
        # WebSocket
        self.ws_manager = WindowsWebSocketManager(self.message_queue)
        
        # Câmeras (9 para 3x3)
        self.cameras = [
            {"id": f"cam{i}", "name": f"CÂMERA {i:02d}", "number": i}
            for i in range(1, 10)
        ]
        
        # Criar UI
        self._create_ui()
        
        # Processar mensagens
        self.root.after(100, self._process_messages)
        
        # Conectar
        self._connect()
    
    def _create_ui(self):
        """Interface simples"""
        # Main frame
        self.main_frame = tk.Frame(self.root, bg='black')
        self.main_frame.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Header
        header = tk.Frame(self.main_frame, bg='gray20', height=50)
        header.pack(fill='x', pady=(0, 10))
        header.pack_propagate(False)
        
        # Título
        tk.Label(
            header,
            text="🎬 CFTV MATRIX - WINDOWS",
            font=('Arial', 16, 'bold'),
            bg='gray20',
            fg='white'
        ).pack(side='left', padx=20)
        
        # Grid selector
        tk.Label(
            header,
            text="Grid:",
            font=('Arial', 11),
            bg='gray20',
            fg='white'
        ).pack(side='left', padx=(20, 5))
        
        self.grid_var = tk.StringVar(value="3x3")
        grid_combo = ttk.Combobox(
            header,
            textvariable=self.grid_var,
            values=['1x1', '2x2', '3x3', '4x4'],
            width=6,
            state='readonly'
        )
        grid_combo.pack(side='left', padx=5)
        grid_combo.bind('<<ComboboxSelected>>', self._change_grid)
        
        # Status
        self.status_label = tk.Label(
            header,
            text="🔴 DESCONECTADO",
            font=('Arial', 11),
            bg='gray20',
            fg='red'
        )
        self.status_label.pack(side='right', padx=20)
        
        # Grid container
        self.grid_container = tk.Frame(self.main_frame, bg='black')
        self.grid_container.pack(fill='both', expand=True)
        
        # Status bar
        status_bar = tk.Frame(self.main_frame, bg='gray20', height=30)
        status_bar.pack(fill='x', side='bottom', pady=(10, 0))
        status_bar.pack_propagate(False)
        
        # Botões
        btn_frame = tk.Frame(status_bar, bg='gray20')
        btn_frame.pack(side='left', padx=20)
        
        self.connect_btn = tk.Button(
            btn_frame,
            text="Conectar",
            command=self._toggle_connect,
            bg='green',
            fg='white',
            width=10
        )
        self.connect_btn.pack(side='left', padx=5)
        
        self.all_btn = tk.Button(
            btn_frame,
            text="Todas",
            command=self._subscribe_all,
            bg='blue',
            fg='white',
            width=8,
            state='disabled'
        )
        self.all_btn.pack(side='left', padx=5)
        
        # Stats
        self.stats_label = tk.Label(
            status_bar,
            text="0/9",
            font=('Arial', 10),
            bg='gray20',
            fg='yellow'
        )
        self.stats_label.pack(side='left', padx=20)
        
        # Hora
        self.time_label = tk.Label(
            status_bar,
            text="--:--:--",
            font=('Arial', 10),
            bg='gray20',
            fg='white'
        )
        self.time_label.pack(side='right', padx=20)
        
        # Atualizar hora
        self._update_clock()
        
        # Criar grid
        self._create_grid()
    
    def _create_grid(self):
        """Cria grid de câmeras"""
        # Limpar
        for widget in self.grid_container.winfo_children():
            widget.destroy()
        
        # Configurar grid
        for i in range(self.grid_size):
            self.grid_container.grid_rowconfigure(i, weight=1)
            self.grid_container.grid_columnconfigure(i, weight=1)
        
        # Criar tiles
        total = self.grid_size * self.grid_size
        for i in range(min(total, len(self.cameras))):
            cam = self.cameras[i]
            tile = SimpleCameraTile(
                self.grid_container,
                cam['id'],
                cam['name'],
                cam['number']
            )
            self.camera_tiles[cam['id']] = tile
            
            # Posicionar
            row = i // self.grid_size
            col = i % self.grid_size
            tile.widget.grid(
                row=row,
                column=col,
                sticky='nsew',
                padx=2,
                pady=2
            )
    
    def _change_grid(self, event=None):
        """Muda grid"""
        try:
            size = int(self.grid_var.get().split('x')[0])
            self.grid_size = size
            self._create_grid()
            
            # Re-subscribe
            if self.connected:
                self._subscribe_all()
        except:
            pass
    
    def _update_clock(self):
        """Atualiza relógio"""
        if self.running:
            self.time_label.config(text=datetime.now().strftime("%H:%M:%S"))
            self.root.after(1000, self._update_clock)
    
    def _connect(self):
        """Conecta"""
        self.status_label.config(text="🟡 CONECTANDO...", fg='orange')
        self.connect_btn.config(text="Conectando...", bg='orange')
        self.ws_manager.start()
    
    def _toggle_connect(self):
        """Alterna conexão"""
        if self.connected:
            self._disconnect()
        else:
            self._connect()
    
    def _disconnect(self):
        """Desconecta"""
        self.connected = False
        self.status_label.config(text="🔴 DESCONECTADO", fg='red')
        self.connect_btn.config(text="Conectar", bg='green')
        self.all_btn.config(state='disabled')
        self.ws_manager.stop()
        
        for tile in self.camera_tiles.values():
            tile.show_placeholder()
    
    def _subscribe_all(self):
        """Inscreve todas"""
        for cam_id in self.camera_tiles:
            self._subscribe_camera(cam_id)
    
    def _subscribe_camera(self, camera_id):
        """Inscreve câmera"""
        if camera_id in self.camera_tiles:
            tile = self.camera_tiles[camera_id]
            if not tile.subscribed:
                tile.subscribe()
                self.ws_manager.send_command({
                    'action': 'subscribe',
                    'cameraId': camera_id
                })
    
    def _process_messages(self):
        """Processa mensagens"""
        try:
            while not self.message_queue.empty():
                msg_type, data = self.message_queue.get_nowait()
                
                if msg_type == 'status':
                    if data == 'connected':
                        self.connected = True
                        self.status_label.config(text="🟢 CONECTADO", fg='green')
                        self.connect_btn.config(text="Desconectar", bg='red')
                        self.all_btn.config(state='normal')
                        
                        # Subscribe
                        self.root.after(1000, self._subscribe_all)
                    else:
                        self._disconnect()
                
                elif msg_type == 'frame':
                    self._handle_frame(data)
        
        except queue.Empty:
            pass
        
        if self.running:
            self.root.after(50, self._process_messages)
    
    def _handle_frame(self, data):
        """Processa frame"""
        try:
            camera_id = data.get('cameraId')
            frame_data = data.get('frame')
            fps = data.get('fps', 0)
            
            if camera_id in self.camera_tiles and frame_data:
                self.camera_tiles[camera_id].update_frame(frame_data, fps)
                
                # Atualizar stats
                active = sum(1 for t in self.camera_tiles.values() if t.subscribed)
                total = len(self.camera_tiles)
                self.stats_label.config(text=f"{active}/{total}")
        
        except Exception as e:
            print(f"[HandleFrame] Erro: {e}")
    
    def run(self):
        """Executa"""
        self.root.protocol("WM_DELETE_WINDOW", self._quit)
        self.root.mainloop()
    
    def _quit(self):
        """Encerra"""
        self.running = False
        self.ws_manager.stop()
        self.root.quit()

# ============ MAIN ============
def main():
    """Função principal"""
    # Verificar dependências
    try:
        from PIL import Image, ImageTk
        import websockets
    except ImportError:
        print("Instale: pip install Pillow websockets")
        return
    
    # Criar app
    root = tk.Tk()
    app = WindowsMatrixApp(root)
    
    # Centralizar
    root.update_idletasks()
    width = root.winfo_width()
    height = root.winfo_height()
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()
    
    x = (screen_width // 2) - (width // 2)
    y = (screen_height // 2) - (height // 2)
    
    root.geometry(f"{width}x{height}+{x}+{y}")
    
    # Executar
    app.run()

if __name__ == "__main__":
    main()