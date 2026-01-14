import tkinter as tk
from tkinter import ttk
import json
import threading
import queue
import struct
import asyncio
import websockets
import time  # <--- ADICIONADO (Corrigindo o NameError)
from PIL import Image, ImageTk
import io
import sys

if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

class MatrixApp:
    def __init__(self, root):
        self.root = root
        self.root.title("CFTV MATRIX V3 - BINARY")
        self.root.geometry("1280x750")
        self.root.configure(bg='#050505')
        
        self.queue = queue.Queue(maxsize=100)
        self.tiles = {}
        self.running = True
        
        self._setup_ui()
        
        # Thread do WebSocket com reconexão automática
        self.ws_thread = threading.Thread(target=self._ws_loop, daemon=True)
        self.ws_thread.start()
        
        self._update_ui()

    def _setup_ui(self):
        # Grid 5x3 para 15 câmeras
        container = tk.Frame(self.root, bg='black')
        container.pack(fill='both', expand=True, padx=2, pady=2)
        
        for r in range(3): container.grid_rowconfigure(r, weight=1)
        for c in range(5): container.grid_columnconfigure(c, weight=1)

        for i in range(1, 16):
            cid = f"cam{i}"
            f = tk.Frame(container, bg='#111', highlightthickness=1, highlightbackground='#222')
            f.grid(row=(i-1)//5, column=(i-1)%5, sticky='nsew', padx=1, pady=1)
            
            lbl_title = tk.Label(f, text=f"CAM {i:02d}", bg='#111', fg='#00adb5', font=('Arial', 8, 'bold'))
            lbl_title.pack(side='top', fill='x')
            
            img_lbl = tk.Label(f, bg='black', text="CONECTANDO...", fg="#444")
            img_lbl.pack(fill='both', expand=True)
            self.tiles[cid] = img_lbl

    def _ws_loop(self):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        async def connect_and_listen():
            # Aumentado timeout para o Windows não dar erro de handshake
            async with websockets.connect("ws://localhost:9001", open_timeout=20) as ws:
                print("✅ Conectado ao servidor!")
                for cid in self.tiles.keys():
                    await ws.send(json.dumps({"action": "subscribe", "cameraId": cid}))
                
                async for msg in ws:
                    if not self.running: break
                    if isinstance(msg, bytes):
                        # Desempacota ID (12 bytes) e Sequência (4 bytes)
                        cam_id_raw = msg[:12]
                        cam_id = cam_id_raw.decode('ascii').strip('\x00')
                        img_bytes = msg[16:]
                        
                        if not self.queue.full():
                            self.queue.put((cam_id, img_bytes))

        while self.running:
            try:
                loop.run_until_complete(connect_and_listen())
            except Exception as e:
                print(f"❌ Erro de conexão: {e}. Tentando em 3s...")
                time.sleep(3) # Agora o time existe!

    def _update_ui(self):
        if not self.running: return
        
        try:
            # Processa até 15 mensagens por ciclo de UI para manter fluidez
            for _ in range(15):
                if self.queue.empty(): break
                cid, img_bytes = self.queue.get_nowait()
                
                if cid in self.tiles:
                    img = Image.open(io.BytesIO(img_bytes))
                    photo = ImageTk.PhotoImage(img)
                    self.tiles[cid].config(image=photo, text="")
                    self.tiles[cid].image = photo 
        except Exception as e:
            pass
            
        self.root.after(10, self._update_ui)

if __name__ == "__main__":
    root = tk.Tk()
    app = MatrixApp(root)
    
    def on_close():
        app.running = False
        root.destroy()
        sys.exit(0)
        
    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()