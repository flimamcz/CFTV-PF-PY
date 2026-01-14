"""
FRONTEND SIMPLES - 2 CÂMERAS NO GRID
Arquitetura: Minimalista e Funcional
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

class TwoCamerasApp:
    """Aplicação simples para 2 câmeras em grid"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("CCTV - 2 Câmeras")
        self.root.geometry("1000x700")
        self.root.configure(bg='black')
        
        # Configurações
        self.ws_url = "ws://localhost:9001"
        self.cameras = ["cam1", "cam2"]  # Duas câmeras
        self.running = True
        
        # Sistema de mensagens
        self.message_queue = queue.Queue()
        
        # Estado
        self.connected = False
        self.ws = None
        self.ws_thread = None
        
        # Cache de imagens
        self.images = {}
        
        # Criar interface
        self._create_ui()
        
        # Iniciar processamento de mensagens
        self.root.after(100, self._process_messages)
        
        # Conectar automaticamente
        self._connect_websocket()
    
    def _create_ui(self):
        """Cria interface simples com 2 câmeras"""
        # Frame principal
        main_frame = tk.Frame(self.root, bg='black')
        main_frame.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Título
        title_label = tk.Label(
            main_frame,
            text="🎬 CÂMERAS 1 & 2 - MONITORAMENTO",
            font=('Arial', 16, 'bold'),
            bg='black',
            fg='white'
        )
        title_label.pack(pady=10)
        
        # Container GRID com 2 câmeras
        grid_frame = tk.Frame(main_frame, bg='black')
        grid_frame.pack(fill='both', expand=True, pady=10)
        
        # Dividir em 2 colunas
        grid_frame.columnconfigure(0, weight=1)
        grid_frame.columnconfigure(1, weight=1)
        grid_frame.rowconfigure(0, weight=1)
        
        # Câmera 1 (esquerda)
        self.cam1_frame = tk.Frame(
            grid_frame,
            bg='black',
            relief='sunken',
            bd=2
        )
        self.cam1_frame.grid(row=0, column=0, sticky='nsew', padx=5, pady=5)
        
        # Título câmera 1
        cam1_title = tk.Label(
            self.cam1_frame,
            text="CÂMERA 1 - INTELBRAS 01",
            font=('Arial', 12, 'bold'),
            bg='black',
            fg='white'
        )
        cam1_title.pack(pady=5)
        
        # Label para imagem câmera 1
        self.cam1_label = tk.Label(
            self.cam1_frame,
            bg='black',
            text="Aguardando...",
            fg='gray',
            font=('Arial', 10)
        )
        self.cam1_label.pack(fill='both', expand=True)
        
        # FPS câmera 1
        self.cam1_fps = tk.Label(
            self.cam1_frame,
            text="0 FPS",
            bg='black',
            fg='yellow',
            font=('Arial', 10, 'bold')
        )
        self.cam1_fps.pack(side='bottom', pady=5)
        
        # Câmera 2 (direita)
        self.cam2_frame = tk.Frame(
            grid_frame,
            bg='black',
            relief='sunken',
            bd=2
        )
        self.cam2_frame.grid(row=0, column=1, sticky='nsew', padx=5, pady=5)
        
        # Título câmera 2
        cam2_title = tk.Label(
            self.cam2_frame,
            text="CÂMERA 2 - INTELBRAS 02",
            font=('Arial', 12, 'bold'),
            bg='black',
            fg='white'
        )
        cam2_title.pack(pady=5)
        
        # Label para imagem câmera 2
        self.cam2_label = tk.Label(
            self.cam2_frame,
            bg='black',
            text="Aguardando...",
            fg='gray',
            font=('Arial', 10)
        )
        self.cam2_label.pack(fill='both', expand=True)
        
        # FPS câmera 2
        self.cam2_fps = tk.Label(
            self.cam2_frame,
            text="0 FPS",
            bg='black',
            fg='yellow',
            font=('Arial', 10, 'bold')
        )
        self.cam2_fps.pack(side='bottom', pady=5)
        
        # Status bar
        status_frame = tk.Frame(main_frame, bg='gray20', height=40)
        status_frame.pack(fill='x', side='bottom')
        status_frame.pack_propagate(False)
        
        # Status da conexão
        self.status_label = tk.Label(
            status_frame,
            text="🔴 Desconectado",
            bg='gray20',
            fg='red',
            font=('Arial', 10)
        )
        self.status_label.pack(side='left', padx=20)
        
        # Contadores
        self.counters_label = tk.Label(
            status_frame,
            text="Câmeras: 0/2",
            bg='gray20',
            fg='cyan',
            font=('Arial', 10)
        )
        self.counters_label.pack(side='left', padx=20)
        
        # Controles
        control_frame = tk.Frame(status_frame, bg='gray20')
        control_frame.pack(side='right', padx=20)
        
        # Botão conectar/desconectar
        self.connect_btn = tk.Button(
            control_frame,
            text="Conectar",
            command=self._toggle_connection,
            bg='green',
            fg='white',
            width=10
        )
        self.connect_btn.pack(side='left', padx=5)
        
        # Botão todas as câmeras
        self.all_cams_btn = tk.Button(
            control_frame,
            text="Todas",
            command=self._subscribe_all,
            bg='blue',
            fg='white',
            width=8,
            state='disabled'
        )
        self.all_cams_btn.pack(side='left', padx=5)
        
        # Hora
        self.time_label = tk.Label(
            status_frame,
            text="--:--:--",
            bg='gray20',
            fg='white',
            font=('Arial', 10)
        )
        self.time_label.pack(side='right', padx=20)
        
        # Atualizar hora
        self._update_time()
        
        # Inicializar cache de imagens
        for cam in self.cameras:
            self.images[cam] = {
                'photo': None,
                'fps': 0,
                'subscribed': False
            }
    
    def _update_time(self):
        """Atualiza hora na barra de status"""
        if self.running:
            self.time_label.config(text=datetime.now().strftime("%H:%M:%S"))
            self.root.after(1000, self._update_time)
    
    def _connect_websocket(self):
        """Conecta ao WebSocket"""
        if self.ws_thread and self.ws_thread.is_alive():
            return
        
        self.status_label.config(text="🟡 Conectando...", fg='orange')
        self.connect_btn.config(text="Conectando...", bg='orange')
        
        self.ws_thread = threading.Thread(target=self._ws_loop, daemon=True)
        self.ws_thread.start()
    
    def _ws_loop(self):
        """Loop da thread WebSocket"""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        while self.running:
            try:
                loop.run_until_complete(self._ws_handler())
            except Exception as e:
                self.message_queue.put(('error', f'Erro: {e}'))
            
            if self.running:
                time.sleep(5)
    
    async def _ws_handler(self):
        """Handler WebSocket"""
        try:
            async with websockets.connect(self.ws_url) as websocket:
                self.ws = websocket
                self.message_queue.put(('status', 'connected'))
                
                # Receber welcome
                try:
                    welcome = await websocket.recv()
                    data = json.loads(welcome)
                    self.message_queue.put(('welcome', data))
                except:
                    pass
                
                # Escutar frames
                async for message in websocket:
                    if not self.running:
                        break
                    
                    try:
                        data = json.loads(message)
                        self.message_queue.put(('frame', data))
                    except:
                        pass
        
        except Exception as e:
            self.message_queue.put(('error', f'Conexão falhou: {e}'))
            self.message_queue.put(('status', 'disconnected'))
    
    def _toggle_connection(self):
        """Alterna conexão"""
        if self.connected:
            self._disconnect()
        else:
            self._connect_websocket()
    
    def _disconnect(self):
        """Desconecta"""
        self.connected = False
        self.status_label.config(text="🔴 Desconectado", fg='red')
        self.connect_btn.config(text="Conectar", bg='green')
        self.all_cams_btn.config(state='disabled')
        
        # Mostrar placeholders
        self.cam1_label.config(
            text="Desconectado\n\nCÂMERA 1",
            image=''
        )
        self.cam2_label.config(
            text="Desconectado\n\nCÂMERA 2",
            image=''
        )
        
        # Resetar FPS
        self.cam1_fps.config(text="0 FPS")
        self.cam2_fps.config(text="0 FPS")
        
        # Resetar estado
        for cam in self.cameras:
            self.images[cam]['subscribed'] = False
    
    def _subscribe_all(self):
        """Inscreve todas as câmeras"""
        if self.ws and self.connected:
            for cam_id in self.cameras:
                if not self.images[cam_id]['subscribed']:
                    self._subscribe_camera(cam_id)
    
    async def _send_command(self, command):
        """Envia comando para o backend"""
        if self.ws:
            try:
                await self.ws.send(json.dumps(command))
            except:
                pass
    
    def _subscribe_camera(self, camera_id):
        """Inscreve em uma câmera"""
        def send_async():
            asyncio.run(self._send_command({
                'action': 'subscribe',
                'cameraId': camera_id
            }))
        
        threading.Thread(target=send_async, daemon=True).start()
        self.images[camera_id]['subscribed'] = True
        
        # Atualizar UI
        if camera_id == 'cam1':
            self.cam1_label.config(text="Conectando...", fg='orange')
        elif camera_id == 'cam2':
            self.cam2_label.config(text="Conectando...", fg='orange')
    
    def _process_messages(self):
        """Processa mensagens da fila"""
        try:
            while not self.message_queue.empty():
                msg_type, data = self.message_queue.get_nowait()
                
                if msg_type == 'status':
                    if data == 'connected':
                        self.connected = True
                        self.status_label.config(text="🟢 Conectado", fg='green')
                        self.connect_btn.config(text="Desconectar", bg='red')
                        self.all_cams_btn.config(state='normal')
                        
                        # Inscrever todas as câmeras após conectar
                        self.root.after(1000, self._subscribe_all)
                    else:
                        self._disconnect()
                
                elif msg_type == 'welcome':
                    print("✅ Conectado ao backend!")
                    self.counters_label.config(text="Câmeras: 0/2")
                
                elif msg_type == 'frame':
                    self._handle_frame(data)
                
                elif msg_type == 'error':
                    print(f"Erro: {data}")
        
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
            
            if camera_id in self.cameras and frame_data:
                # Atualizar FPS
                self.images[camera_id]['fps'] = fps
                
                # Decodificar imagem
                img_bytes = base64.b64decode(frame_data)
                img = Image.open(io.BytesIO(img_bytes))
                
                # Determinar tamanho do container
                if camera_id == 'cam1':
                    container = self.cam1_frame
                    label = self.cam1_label
                    fps_label = self.cam1_fps
                else:  # cam2
                    container = self.cam2_frame
                    label = self.cam2_label
                    fps_label = self.cam2_fps
                
                # Redimensionar para caber no container
                frame_width = container.winfo_width() - 20
                frame_height = container.winfo_height() - 60  # Desconta título e FPS
                
                if frame_width > 10 and frame_height > 10:
                    img.thumbnail((frame_width, frame_height))
                
                # Converter para PhotoImage
                photo = ImageTk.PhotoImage(img)
                
                # Guardar referência
                self.images[camera_id]['photo'] = photo
                
                # Atualizar display
                label.config(image=photo, text='')
                label.image = photo  # Manter referência
                
                # Atualizar FPS
                fps_label.config(text=f"{fps} FPS")
                
                # Atualizar contadores
                active = sum(1 for cam in self.cameras if self.images[cam]['subscribed'])
                self.counters_label.config(text=f"Câmeras: {active}/2")
        
        except Exception as e:
            print(f"Erro ao processar frame {camera_id}: {e}")
            if camera_id == 'cam1':
                self.cam1_label.config(
                    text=f"Erro na imagem\nCâmera 1",
                    image=''
                )
            else:
                self.cam2_label.config(
                    text=f"Erro na imagem\nCâmera 2",
                    image=''
                )
    
    def run(self):
        """Executa aplicação"""
        self.root.protocol("WM_DELETE_WINDOW", self._quit)
        self.root.mainloop()
    
    def _quit(self):
        """Encerra aplicação"""
        self.running = False
        self.root.quit()
        self.root.destroy()

def main():
    """Função principal"""
    # Verificar dependências
    try:
        from PIL import Image, ImageTk
        import websockets
    except ImportError:
        print("Instale as dependências:")
        print("pip install Pillow websockets")
        return
    
    # Criar janela
    root = tk.Tk()
    
    # Criar aplicação
    app = TwoCamerasApp(root)
    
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