"""
VAST MATRIX PROFESSIONAL - Sistema de Grids Dinâmicos
Arquitetura: Professional Grade
Autor: Senior Python Developer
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
from enum import Enum
from dataclasses import dataclass
from typing import Dict, List, Tuple, Optional
import math

# ============ ENUMS & DATA CLASSES ============
class GridType(Enum):
    """Tipos de grid disponíveis"""
    ONE_BY_ONE = "1x1"
    TWO_BY_TWO = "2x2"
    THREE_BY_THREE = "3x3"
    FOUR_BY_FOUR = "4x4"
    FIVE_BY_FIVE = "5x5"
    SIX_BY_SIX = "6x6"
    SEVEN_BY_SEVEN = "7x7"
    EIGHT_BY_EIGHT = "8x8"
    ONE_PLUS_TWO = "1+2"
    ONE_PLUS_FOUR = "1+4"
    ONE_PLUS_FIVE = "1+5"
    ONE_PLUS_NINE = "1+9"
    TWO_PLUS_THREE = "2+3"
    THREE_PLUS_ONE = "3+1"

@dataclass
class CameraConfig:
    """Configuração de câmera"""
    id: str
    name: str
    number: int
    priority: int = 2

@dataclass
class GridCell:
    """Célula do grid"""
    camera_id: str
    row: int
    col: int
    row_span: int = 1
    col_span: int = 1
    is_main: bool = False

# ============ CONFIGURAÇÃO ============
CONFIG = {
    'ws_url': 'ws://localhost:9001',
    'max_cameras': 64,
    'default_grid': GridType.THREE_BY_THREE,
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

# ============ GRID LAYOUT MANAGER ============
class GridLayoutManager:
    """Gerencia layouts de grid complexos"""
    
    @staticmethod
    def get_grid_config(grid_type: GridType) -> Dict:
        """Retorna configuração do grid"""
        configs = {
            # Grids Simétricos
            GridType.ONE_BY_ONE: {'rows': 1, 'cols': 1, 'type': 'symmetric'},
            GridType.TWO_BY_TWO: {'rows': 2, 'cols': 2, 'type': 'symmetric'},
            GridType.THREE_BY_THREE: {'rows': 3, 'cols': 3, 'type': 'symmetric'},
            GridType.FOUR_BY_FOUR: {'rows': 4, 'cols': 4, 'type': 'symmetric'},
            GridType.FIVE_BY_FIVE: {'rows': 5, 'cols': 5, 'type': 'symmetric'},
            GridType.SIX_BY_SIX: {'rows': 6, 'cols': 6, 'type': 'symmetric'},
            GridType.SEVEN_BY_SEVEN: {'rows': 7, 'cols': 7, 'type': 'symmetric'},
            GridType.EIGHT_BY_EIGHT: {'rows': 8, 'cols': 8, 'type': 'symmetric'},
            
            # Grids Híbridos
            GridType.ONE_PLUS_TWO: {'rows': 2, 'cols': 2, 'type': 'hybrid'},
            GridType.ONE_PLUS_FOUR: {'rows': 3, 'cols': 3, 'type': 'hybrid'},
            GridType.ONE_PLUS_FIVE: {'rows': 3, 'cols': 3, 'type': 'hybrid'},
            GridType.ONE_PLUS_NINE: {'rows': 3, 'cols': 3, 'type': 'hybrid'},
            GridType.TWO_PLUS_THREE: {'rows': 3, 'cols': 3, 'type': 'hybrid'},
            GridType.THREE_PLUS_ONE: {'rows': 2, 'cols': 3, 'type': 'hybrid'},
        }
        return configs.get(grid_type, configs[GridType.THREE_BY_THREE])
    
    @staticmethod
    def calculate_cell_positions(grid_type: GridType, num_cameras: int) -> List[GridCell]:
        """Calcula posições das células no grid"""
        config = GridLayoutManager.get_grid_config(grid_type)
        
        if config['type'] == 'symmetric':
            return GridLayoutManager._symmetric_layout(config, num_cameras)
        else:
            return GridLayoutManager._hybrid_layout(grid_type, num_cameras)
    
    @staticmethod
    def _symmetric_layout(config: Dict, num_cameras: int) -> List[GridCell]:
        """Layout simétrico n x n"""
        cells = []
        rows, cols = config['rows'], config['cols']
        
        for i in range(min(num_cameras, rows * cols)):
            row = i // cols
            col = i % cols
            cells.append(GridCell(
                camera_id=f'cam{i+1}',
                row=row,
                col=col,
                row_span=1,
                col_span=1
            ))
        
        return cells
    
    @staticmethod
    def _hybrid_layout(grid_type: GridType, num_cameras: int) -> List[GridCell]:
        """Layouts híbridos personalizados"""
        if grid_type == GridType.ONE_PLUS_TWO:
            # 1 grande + 2 pequenas (layout L invertido)
            return [
                GridCell('cam1', 0, 0, 2, 2, is_main=True),  # Grande (2x2)
                GridCell('cam2', 0, 2, 1, 1),  # Pequena direita-topo
                GridCell('cam3', 1, 2, 1, 1),  # Pequena direita-baixo
            ][:num_cameras]
        
        elif grid_type == GridType.ONE_PLUS_FOUR:
            # 1 grande central + 4 cantos
            return [
                GridCell('cam1', 1, 1, 1, 1, is_main=True),  # Central
                GridCell('cam2', 0, 0, 1, 1),  # Canto superior esquerdo
                GridCell('cam3', 0, 2, 1, 1),  # Canto superior direito
                GridCell('cam4', 2, 0, 1, 1),  # Canto inferior esquerdo
                GridCell('cam5', 2, 2, 1, 1),  # Canto inferior direito
            ][:num_cameras]
        
        elif grid_type == GridType.ONE_PLUS_FIVE:
            # 1 grande + 5 pequenas (layout Piramide)
            return [
                GridCell('cam1', 0, 0, 2, 2, is_main=True),  # Grande (2x2)
                GridCell('cam2', 0, 2, 1, 1),  # Pequena 1
                GridCell('cam3', 1, 2, 1, 1),  # Pequena 2
                GridCell('cam4', 2, 0, 1, 1),  # Pequena 3
                GridCell('cam5', 2, 1, 1, 1),  # Pequena 4
                GridCell('cam6', 2, 2, 1, 1),  # Pequena 5
            ][:num_cameras]
        
        elif grid_type == GridType.ONE_PLUS_NINE:
            # 1 grande central + 8 ao redor (3x3 com central grande)
            return [
                GridCell('cam1', 1, 1, 1, 1, is_main=True),  # Central
                # Topo
                GridCell('cam2', 0, 0, 1, 1),
                GridCell('cam3', 0, 1, 1, 1),
                GridCell('cam4', 0, 2, 1, 1),
                # Meio
                GridCell('cam5', 1, 0, 1, 1),
                GridCell('cam6', 1, 2, 1, 1),
                # Baixo
                GridCell('cam7', 2, 0, 1, 1),
                GridCell('cam8', 2, 1, 1, 1),
                GridCell('cam9', 2, 2, 1, 1),
            ][:num_cameras]
        
        elif grid_type == GridType.TWO_PLUS_THREE:
            # 2 grandes + 3 pequenas
            return [
                GridCell('cam1', 0, 0, 2, 1, is_main=True),  # Grande esquerda
                GridCell('cam2', 0, 1, 2, 1, is_main=True),  # Grande direita
                GridCell('cam3', 2, 0, 1, 1),  # Pequena 1
                GridCell('cam4', 2, 1, 1, 1),  # Pequena 2
                GridCell('cam5', 2, 2, 1, 1),  # Pequena 3
            ][:num_cameras]
        
        elif grid_type == GridType.THREE_PLUS_ONE:
            # 3 grandes + 1 pequena
            return [
                GridCell('cam1', 0, 0, 1, 1, is_main=True),  # Grande 1
                GridCell('cam2', 0, 1, 1, 1, is_main=True),  # Grande 2
                GridCell('cam3', 0, 2, 1, 1, is_main=True),  # Grande 3
                GridCell('cam4', 1, 0, 1, 3),  # Pequena larga embaixo
            ][:num_cameras]
        
        # Fallback para simétrico
        return GridLayoutManager._symmetric_layout(
            {'rows': 3, 'cols': 3, 'type': 'symmetric'},
            num_cameras
        )

# ============ CAMERA TILE PROFISSIONAL ============
class ProfessionalCameraTile:
    """Tile de câmera profissional com cache"""
    
    def __init__(self, parent, camera_id: str, camera_name: str, cell_number: int):
        self.camera_id = camera_id
        self.camera_name = camera_name
        self.cell_number = cell_number
        self.parent = parent
        
        # Estado
        self.subscribed = False
        self.fps = 0
        self.frame_count = 0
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
        self.placeholder_image = None
        
        # Mostrar placeholder inicial
        self.show_placeholder()
    
    def _create_header(self):
        """Cria header do tile"""
        header = tk.Frame(self.frame, bg='black', height=25)
        header.pack(fill='x', side='top')
        header.pack_propagate(False)
        
        # Número da célula
        tk.Label(
            header,
            text=f"{self.cell_number}",
            bg='black',
            fg=CONFIG['colors']['primary'],
            font=('Segoe UI', 9, 'bold'),
            padx=5
        ).pack(side='left')
        
        # Nome da câmera
        self.name_label = tk.Label(
            header,
            text=self.camera_name,
            bg='black',
            fg='white',
            font=('Segoe UI', 9),
            anchor='w'
        )
        self.name_label.pack(side='left', fill='x', expand=True, padx=5)
        
        # Status indicator
        self.status_indicator = tk.Canvas(
            header,
            width=10,
            height=10,
            bg='black',
            highlightthickness=0
        )
        self.status_indicator.create_oval(2, 2, 8, 8, fill='red')
        self.status_indicator.pack(side='right', padx=5)
    
    def _create_placeholder(self):
        """Cria placeholder visual"""
        self.placeholder_frame = tk.Frame(
            self.video_container,
            bg='#0a0a0f'
        )
        
        tk.Label(
            self.placeholder_frame,
            text="📷",
            font=('Segoe UI', 24),
            bg='#0a0a0f',
            fg='#4a5568'
        ).pack(pady=(0, 10))
        
        tk.Label(
            self.placeholder_frame,
            text=f"CÂMERA {self.cell_number}",
            font=('Segoe UI', 10, 'bold'),
            bg='#0a0a0f',
            fg='#4a5568'
        ).pack()
        
        tk.Label(
            self.placeholder_frame,
            text="AGUARDANDO CONEXÃO",
            font=('Segoe UI', 8),
            bg='#0a0a0f',
            fg='#666666'
        ).pack()
    
    def update_frame(self, frame_data: str, fps_value: int):
        """Atualiza frame da câmera"""
        try:
            # Decodificar base64
            img_bytes = base64.b64decode(frame_data)
            img = Image.open(io.BytesIO(img_bytes))
            
            # Redimensionar mantendo aspecto
            container_width = self.video_container.winfo_width()
            container_height = self.video_container.winfo_height()
            
            if container_width > 10 and container_height > 10:
                img.thumbnail(
                    (container_width, container_height),
                    Image.Resampling.LANCZOS
                )
            
            # Converter para PhotoImage
            self.current_image = ImageTk.PhotoImage(img)
            
            # Atualizar display
            self.image_label.config(image=self.current_image)
            self.placeholder_frame.place_forget()
            
            # Atualizar status
            self.fps = fps_value
            current_time = time.time()
            
            if current_time - self.last_frame_time > 1.0:
                self.last_frame_time = current_time
            
            # Atualizar indicador
            self.status_indicator.delete('all')
            self.status_indicator.create_oval(2, 2, 8, 8, fill=CONFIG['colors']['success'])
            
            self.subscribed = True
            
        except Exception as e:
            print(f"[Tile {self.camera_id}] Erro: {e}")
            self.show_placeholder()
    
    def show_placeholder(self):
        """Mostra placeholder"""
        self.placeholder_frame.place(relx=0.5, rely=0.5, anchor='center')
        self.status_indicator.delete('all')
        self.status_indicator.create_oval(2, 2, 8, 8, fill=CONFIG['colors']['danger'])
        self.subscribed = False
    
    def subscribe(self):
        """Marca como inscrito"""
        self.status_indicator.delete('all')
        self.status_indicator.create_oval(2, 2, 8, 8, fill=CONFIG['colors']['warning'])
        self.subscribed = True
    
    @property
    def widget(self):
        """Retorna widget Tkinter"""
        return self.frame

# ============ WEBSOCKET MANAGER ROBUSTO ============
class RobustWebSocketManager:
    """Gerencia conexão WebSocket com reconexão automática"""
    
    def __init__(self, message_queue: queue.Queue):
        self.message_queue = message_queue
        self.ws = None
        self.running = False
        self.thread = None
        self.reconnect_attempts = 0
    
    def start(self):
        """Inicia conexão"""
        if self.thread and self.thread.is_alive():
            return
        
        self.running = True
        self.thread = threading.Thread(
            target=self._run_loop,
            daemon=True
        )
        self.thread.start()
    
    def stop(self):
        """Para conexão"""
        self.running = False
    
    def _run_loop(self):
        """Loop principal da thread"""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        while self.running:
            try:
                loop.run_until_complete(self._connect_and_listen())
            except Exception as e:
                self.message_queue.put(('error', f'WebSocket error: {e}'))
            
            if self.running:
                # Backoff exponencial para reconexão
                delay = min(30, 5 * (2 ** self.reconnect_attempts))
                time.sleep(delay)
                self.reconnect_attempts += 1
    
    async def _connect_and_listen(self):
        """Conecta e escuta mensagens"""
        try:
            async with websockets.connect(CONFIG['ws_url']) as websocket:
                self.ws = websocket
                self.reconnect_attempts = 0
                self.message_queue.put(('status', 'connected'))
                
                # Receber welcome
                try:
                    welcome = await websocket.recv()
                    data = json.loads(welcome)
                    self.message_queue.put(('welcome', data))
                except Exception as e:
                    self.message_queue.put(('error', f'Welcome error: {e}'))
                
                # Escutar mensagens
                async for message in websocket:
                    if not self.running:
                        break
                    
                    try:
                        data = json.loads(message)
                        self.message_queue.put(('frame', data))
                    except json.JSONDecodeError:
                        pass
        
        except Exception as e:
            if self.running:
                self.message_queue.put(('status', 'disconnected'))
                self.message_queue.put(('error', f'Connection failed: {e}'))
    
    async def send_command(self, command: Dict):
        """Envia comando para o backend"""
        if self.ws:
            try:
                await self.ws.send(json.dumps(command))
            except Exception as e:
                self.message_queue.put(('error', f'Send failed: {e}'))

# ============ MAIN APPLICATION ============
class ProfessionalMatrixApp:
    """Aplicação principal profissional"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("VAST MATRIX PROFESSIONAL")
        self.root.geometry("1400x900")
        self.root.configure(bg=CONFIG['colors']['darker'])
        
        # Estado
        self.running = True
        self.connected = False
        self.current_grid = CONFIG['default_grid']
        self.camera_tiles = {}
        self.active_subscriptions = set()
        
        # Sistema de mensagens
        self.message_queue = queue.Queue()
        
        # Gerenciadores
        self.ws_manager = RobustWebSocketManager(self.message_queue)
        
        # Configuração das câmeras (todas as 15 do seu backend)
        self.cameras = [
            CameraConfig(f"cam{i}", f"INTELBRAS {i:02d}", i, 1 if i <= 3 else 2)
            for i in range(1, 16)
        ]
        
        # Inicializar UI
        self._setup_ui()
        
        # Iniciar processamento
        self.root.after(100, self._process_messages)
        
        # Conectar ao backend
        self._connect_backend()
    
    def _setup_ui(self):
        """Configura interface profissional"""
        # Frame principal
        self.main_frame = tk.Frame(self.root, bg=CONFIG['colors']['darker'])
        self.main_frame.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Header
        self._create_header()
        
        # Grid container
        self.grid_container = tk.Frame(
            self.main_frame,
            bg='black'
        )
        self.grid_container.pack(fill='both', expand=True, pady=10)
        
        # Status bar
        self._create_status_bar()
        
        # Criar tiles iniciais
        self._create_camera_tiles()
        
        # Aplicar grid padrão
        self._apply_grid(self.current_grid)
    
    def _create_header(self):
        """Cria header profissional"""
        header = tk.Frame(
            self.main_frame,
            bg=CONFIG['colors']['dark'],
            height=60
        )
        header.pack(fill='x', pady=(0, 5))
        header.pack_propagate(False)
        
        # Logo
        logo_frame = tk.Frame(header, bg=CONFIG['colors']['dark'])
        logo_frame.pack(side='left', padx=20)
        
        tk.Label(
            logo_frame,
            text="⚡",
            font=('Segoe UI', 24),
            bg=CONFIG['colors']['dark'],
            fg=CONFIG['colors']['primary']
        ).pack(side='left')
        
        tk.Label(
            logo_frame,
            text="VAST MATRIX",
            font=('Segoe UI', 18, 'bold'),
            bg=CONFIG['colors']['dark'],
            fg='white'
        ).pack(side='left', padx=10)
        
        # Grid selector
        self._create_grid_selector(header)
        
        # Status indicator
        self._create_status_indicator(header)
    
    def _create_grid_selector(self, parent):
        """Cria seletor de grid"""
        selector_frame = tk.Frame(parent, bg=CONFIG['colors']['dark'])
        selector_frame.pack(side='left', padx=20, fill='both', expand=True)
        
        tk.Label(
            selector_frame,
            text="GRID:",
            font=('Segoe UI', 11),
            bg=CONFIG['colors']['dark'],
            fg='#8f9ba8'
        ).pack(side='left', padx=(0, 10))
        
        # Frame para botões
        buttons_frame = tk.Frame(selector_frame, bg=CONFIG['colors']['dark'])
        buttons_frame.pack(side='left')
        
        # Botões de grid
        self.grid_buttons = {}
        grid_types = [
            ('1x1', GridType.ONE_BY_ONE),
            ('2x2', GridType.TWO_BY_TWO),
            ('3x3', GridType.THREE_BY_THREE),
            ('4x4', GridType.FOUR_BY_FOUR),
            ('5x5', GridType.FIVE_BY_FIVE),
            ('6x6', GridType.SIX_BY_SIX),
            ('7x7', GridType.SEVEN_BY_SEVEN),
            ('8x8', GridType.EIGHT_BY_EIGHT),
            ('1+2', GridType.ONE_PLUS_TWO),
            ('1+4', GridType.ONE_PLUS_FOUR),
            ('1+5', GridType.ONE_PLUS_FIVE),
            ('1+9', GridType.ONE_PLUS_NINE),
            ('2+3', GridType.TWO_PLUS_THREE),
            ('3+1', GridType.THREE_PLUS_ONE),
        ]
        
        for i, (label, grid_type) in enumerate(grid_types):
            btn = tk.Button(
                buttons_frame,
                text=label,
                font=('Segoe UI', 9, 'bold'),
                width=4,
                height=1,
                relief='flat',
                bg='#1a1a1a',
                fg='white',
                activebackground=CONFIG['colors']['primary'],
                activeforeground='white',
                command=lambda gt=grid_type: self._change_grid(gt)
            )
            btn.pack(side='left', padx=2)
            self.grid_buttons[grid_type] = btn
            
            # Destacar grid padrão
            if grid_type == self.current_grid:
                btn.config(bg=CONFIG['colors']['primary'])
    
    def _create_status_indicator(self, parent):
        """Cria indicador de status"""
        status_frame = tk.Frame(parent, bg=CONFIG['colors']['dark'])
        status_frame.pack(side='right', padx=20)
        
        # Status dot
        self.status_dot = tk.Canvas(
            status_frame,
            width=12,
            height=12,
            bg=CONFIG['colors']['dark'],
            highlightthickness=0
        )
        self.status_dot.create_oval(2, 2, 10, 10, fill=CONFIG['colors']['danger'])
        self.status_dot.pack(side='left', padx=(0, 10))
        
        # Status text
        self.status_text = tk.Label(
            status_frame,
            text="DESCONECTADO",
            font=('Segoe UI', 11),
            bg=CONFIG['colors']['dark'],
            fg='#8f9ba8'
        )
        self.status_text.pack(side='left', padx=(0, 20))
        
        # Stats
        self.stats_label = tk.Label(
            status_frame,
            text="0/15",
            font=('Segoe UI', 11, 'bold'),
            bg='#1a1a1a',
            fg='white',
            padx=10,
            pady=2
        )
        self.stats_label.pack(side='left')
    
    def _create_status_bar(self):
        """Cria barra de status"""
        status_bar = tk.Frame(
            self.main_frame,
            bg=CONFIG['colors']['dark'],
            height=30
        )
        status_bar.pack(fill='x', side='bottom', pady=(5, 0))
        status_bar.pack_propagate(False)
        
        # Controles
        controls_frame = tk.Frame(status_bar, bg=CONFIG['colors']['dark'])
        controls_frame.pack(side='left', padx=20)
        
        # Botão conectar
        self.connect_btn = tk.Button(
            controls_frame,
            text="Conectar",
            command=self._toggle_connection,
            bg=CONFIG['colors']['success'],
            fg='white',
            font=('Segoe UI', 10),
            width=10
        )
        self.connect_btn.pack(side='left', padx=5)
        
        # Botão todas as câmeras
        self.all_cams_btn = tk.Button(
            controls_frame,
            text="Todas",
            command=self._subscribe_all,
            bg=CONFIG['colors']['primary'],
            fg='white',
            font=('Segoe UI', 10),
            width=8,
            state='disabled'
        )
        self.all_cams_btn.pack(side='left', padx=5)
        
        # Hora
        self.time_label = tk.Label(
            status_bar,
            text=datetime.now().strftime('%H:%M:%S'),
            font=('Segoe UI', 10),
            bg=CONFIG['colors']['dark'],
            fg='white'
        )
        self.time_label.pack(side='right', padx=20)
        
        # Atualizar hora
        self._update_clock()
    
    def _update_clock(self):
        """Atualiza relógio"""
        if self.running:
            self.time_label.config(text=datetime.now().strftime('%H:%M:%S'))
            self.root.after(1000, self._update_clock)
    
    def _create_camera_tiles(self):
        """Cria tiles para todas as câmeras"""
        for camera in self.cameras[:CONFIG['max_cameras']]:
            tile = ProfessionalCameraTile(
                self.grid_container,
                camera.id,
                camera.name,
                camera.number
            )
            self.camera_tiles[camera.id] = tile
    
    def _apply_grid(self, grid_type: GridType):
        """Aplica layout de grid"""
        # Limpar grid atual
        for widget in self.grid_container.winfo_children():
            widget.place_forget()
        
        # Obter configuração do grid
        config = GridLayoutManager.get_grid_config(grid_type)
        
        # Configurar grid container
        for i in range(config['rows']):
            self.grid_container.grid_rowconfigure(i, weight=1)
        for i in range(config['cols']):
            self.grid_container.grid_columnconfigure(i, weight=1)
        
        # Calcular posições das células
        cells = GridLayoutManager.calculate_cell_positions(
            grid_type,
            len(self.camera_tiles)
        )
        
        # Posicionar tiles
        for cell in cells:
            if cell.camera_id in self.camera_tiles:
                tile = self.camera_tiles[cell.camera_id]
                
                # Calcular posição relativa
                rel_width = cell.col_span / config['cols']
                rel_height = cell.row_span / config['rows']
                rel_x = cell.col / config['cols']
                rel_y = cell.row / config['rows']
                
                # Posicionar com padding
                pad = 2
                tile.widget.place(
                    relx=rel_x,
                    rely=rel_y,
                    relwidth=rel_width,
                    relheight=rel_height,
                    x=pad,
                    y=pad,
                    width=-pad*2,
                    height=-pad*2
                )
        
        self.current_grid = grid_type
    
    def _change_grid(self, grid_type: GridType):
        """Muda o grid atual"""
        # Atualizar botões
        for gt, btn in self.grid_buttons.items():
            if gt == grid_type:
                btn.config(bg=CONFIG['colors']['primary'])
            else:
                btn.config(bg='#1a1a1a')
        
        # Aplicar novo grid
        self._apply_grid(grid_type)
        
        # Re-subscribir câmeras visíveis
        if self.connected:
            self.root.after(500, self._subscribe_visible)
    
    def _connect_backend(self):
        """Conecta ao backend"""
        self.ws_manager.start()
        self.status_text.config(text="CONECTANDO...")
        self.status_dot.delete('all')
        self.status_dot.create_oval(2, 2, 10, 10, fill=CONFIG['colors']['warning'])
    
    def _toggle_connection(self):
        """Alterna conexão"""
        if self.connected:
            self._disconnect()
        else:
            self._connect_backend()
    
    def _disconnect(self):
        """Desconecta do backend"""
        self.connected = False
        self.ws_manager.stop()
        
        self.status_text.config(text="DESCONECTADO")
        self.status_dot.delete('all')
        self.status_dot.create_oval(2, 2, 10, 10, fill=CONFIG['colors']['danger'])
        
        self.connect_btn.config(text="Conectar", bg=CONFIG['colors']['success'])
        self.all_cams_btn.config(state='disabled')
        
        # Mostrar placeholders
        for tile in self.camera_tiles.values():
            tile.show_placeholder()
        
        self.active_subscriptions.clear()
        self._update_stats()
    
    def _subscribe_all(self):
        """Inscreve todas as câmeras"""
        for camera_id in self.camera_tiles:
            self._subscribe_camera(camera_id)
    
    def _subscribe_visible(self):
        """Inscreve apenas câmeras visíveis no grid atual"""
        # Obter células visíveis no grid atual
        cells = GridLayoutManager.calculate_cell_positions(
            self.current_grid,
            len(self.camera_tiles)
        )
        
        for cell in cells:
            if cell.camera_id in self.camera_tiles:
                self._subscribe_camera(cell.camera_id)
    
    def _subscribe_camera(self, camera_id: str):
        """Inscreve em uma câmera"""
        if camera_id in self.camera_tiles:
            tile = self.camera_tiles[camera_id]
            
            if not tile.subscribed and camera_id not in self.active_subscriptions:
                tile.subscribe()
                self.active_subscriptions.add(camera_id)
                
                # Enviar comando de subscribe
                def send_command():
                    asyncio.run(self.ws_manager.send_command({
                        'action': 'subscribe',
                        'cameraId': camera_id
                    }))
                
                threading.Thread(target=send_command, daemon=True).start()
    
    def _process_messages(self):
        """Processa mensagens da fila"""
        try:
            while not self.message_queue.empty():
                msg_type, data = self.message_queue.get_nowait()
                
                if msg_type == 'status':
                    self._handle_status(data)
                elif msg_type == 'welcome':
                    self._handle_welcome(data)
                elif msg_type == 'frame':
                    self._handle_frame(data)
                elif msg_type == 'error':
                    print(f"❌ {data}")
        
        except queue.Empty:
            pass
        
        if self.running:
            self.root.after(50, self._process_messages)
    
    def _handle_status(self, status: str):
        """Processa mudança de status"""
        if status == 'connected':
            self.connected = True
            self.status_text.config(text="CONECTADO")
            self.status_dot.delete('all')
            self.status_dot.create_oval(2, 2, 10, 10, fill=CONFIG['colors']['success'])
            
            self.connect_btn.config(text="Desconectar", bg=CONFIG['colors']['danger'])
            self.all_cams_btn.config(state='normal')
            
            # Inscrever câmeras visíveis após conectar
            self.root.after(1000, self._subscribe_visible)
        
        else:  # disconnected
            self._disconnect()
    
    def _handle_welcome(self, data: Dict):
        """Processa mensagem de boas-vindas"""
        print("✅ Conectado ao backend")
        self._update_stats()
    
    def _handle_frame(self, data: Dict):
        """Processa frame recebido"""
        camera_id = data.get('cameraId')
        frame_data = data.get('frame')
        fps = data.get('fps', 0)
        
        if camera_id in self.camera_tiles and frame_data:
            self.camera_tiles[camera_id].update_frame(frame_data, fps)
            self._update_stats()
    
    def _update_stats(self):
        """Atualiza estatísticas"""
        active = sum(1 for tile in self.camera_tiles.values() if tile.subscribed)
        total = len(self.camera_tiles)
        self.stats_label.config(text=f"{active}/{total}")
    
    def run(self):
        """Executa aplicação"""
        self.root.protocol("WM_DELETE_WINDOW", self._quit)
        self.root.mainloop()
    
    def _quit(self):
        """Encerra aplicação"""
        self.running = False
        self.ws_manager.stop()
        self.root.quit()
        self.root.destroy()

# ============ MAIN EXECUTION ============
def main():
    """Função principal"""
    # Verificar dependências
    try:
        from PIL import Image, ImageTk
        import websockets
    except ImportError as e:
        print(f"❌ Dependência faltando: {e}")
        print("Instale com: pip install Pillow websockets")
        return
    
    # Criar aplicação
    root = tk.Tk()
    app = ProfessionalMatrixApp(root)
    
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