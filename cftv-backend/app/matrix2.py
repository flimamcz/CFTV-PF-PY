import asyncio, json, base64, threading, time, io, sys
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk
import websockets

WS_URL = "ws://127.0.0.1:9001"   # ⚠️ force localhost

CAMERAS = [
    {"id": "cam1", "name": "INTELBRAS 01"},
    {"id": "cam2", "name": "INTELBRAS 02"},
    {"id": "cam3", "name": "INTELBRAS 03"},
    {"id": "cam4", "name": "INTELBRAS 04"},
]

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}")
    sys.stdout.flush()

class Cell:
    def __init__(self, parent, index):
        self.index = index
        self.camera = None
        self.last_time = 0

        self.frame = tk.Frame(parent, bg="black", bd=1)
        self.label = tk.Label(self.frame, bg="black")
        self.label.pack(fill="both", expand=True)

        self.info = tk.Label(
            self.frame,
            text="AGUARDANDO",
            fg="#00ff88",
            bg="black",
            anchor="nw",
            font=("Consolas", 9)
        )
        self.info.place(x=5, y=5)

    def update(self, img, fps):
        self.label.configure(image=img)
        self.label.image = img
        self.info.configure(text=f"{self.camera['name']}\n{fps} FPS")

class VASTMatrixTK:
    def __init__(self, root):
        self.root = root
        self.root.title("VAST MATRIX TK - DEBUG")
        self.root.geometry("1200x800")

        self.loop = asyncio.new_event_loop()
        self.ws = None

        self.cells = []
        self.camera_map = {}

        self.build_ui()

        log("Iniciando thread asyncio")
        threading.Thread(target=self.start_async, daemon=True).start()

    def build_ui(self):
        top = ttk.Frame(self.root)
        top.pack(fill="x")

        ttk.Label(top, text="GRID").pack(side="left")
        self.grid_sel = ttk.Combobox(
            top, values=[f"{i}x{i}" for i in range(1, 9)],
            width=5, state="readonly"
        )
        self.grid_sel.set("2x2")
        self.grid_sel.pack(side="left", padx=5)
        self.grid_sel.bind("<<ComboboxSelected>>", self.change_grid)

        self.matrix = tk.Frame(self.root, bg="black")
        self.matrix.pack(fill="both", expand=True)

        self.create_grid(2)

    def create_grid(self, size):
        log(f"Criando grid {size}x{size}")

        for c in self.cells:
            c.frame.destroy()

        self.cells.clear()
        self.camera_map.clear()

        for r in range(size):
            self.matrix.rowconfigure(r, weight=1)
            for c in range(size):
                self.matrix.columnconfigure(c, weight=1)
                idx = len(self.cells)
                cell = Cell(self.matrix, idx)
                cell.frame.grid(row=r, column=c, sticky="nsew")
                self.cells.append(cell)

        for i, cam in enumerate(CAMERAS):
            if i < len(self.cells):
                self.cells[i].camera = cam
                self.camera_map[cam["id"]] = self.cells[i]
                log(f"Mapeado {cam['id']} → célula {i}")

    def change_grid(self, _):
        size = int(self.grid_sel.get().split("x")[0])
        self.create_grid(size)
        self.start_all_cameras()

    def start_async(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_until_complete(self.connect())

    async def connect(self):
        log("Conectando WebSocket...")
        try:
            self.ws = await websockets.connect(
                WS_URL,
                max_size=None
            )
            log("WebSocket CONECTADO")

            self.start_all_cameras()

            async for msg in self.ws:
                log(f"Mensagem recebida ({len(msg)} bytes)")
                try:
                    data = json.loads(msg)
                except Exception as e:
                    log(f"Erro JSON: {e}")
                    continue

                log(f"Tipo da mensagem: {data.get('type')}")

                if data.get("type") == "frame":
                    self.handle_frame(data)

        except Exception as e:
            log(f"ERRO WebSocket: {e}")

    def start_all_cameras(self):
        if not self.ws:
            log("WS ainda não conectado, não vou subscrever")
            return

        log("Enviando subscribe para câmeras")

        for cam in CAMERAS:
            msg = {
                "action": "subscribe",
                "cameraId": cam["id"]
            }
            log(f"→ subscribe {cam['id']}")
            asyncio.run_coroutine_threadsafe(
                self.ws.send(json.dumps(msg)),
                self.loop
            )
            time.sleep(0.2)

    def handle_frame(self, data):
        cam_id = data.get("cameraId")
        log(f"Frame recebido da câmera {cam_id}")

        cell = self.camera_map.get(cam_id)
        if not cell:
            log(f"⚠️ Nenhuma célula mapeada para {cam_id}")
            return

        try:
            img = Image.open(io.BytesIO(base64.b64decode(data["frame"])))
            img = img.resize(
                (cell.frame.winfo_width(), cell.frame.winfo_height()),
                Image.BILINEAR
            )
            tk_img = ImageTk.PhotoImage(img)

            self.root.after(0, lambda: cell.update(tk_img, data.get("fps", 0)))

        except Exception as e:
            log(f"Erro ao renderizar frame: {e}")

if __name__ == "__main__":
    root = tk.Tk()
    VASTMatrixTK(root)
    root.mainloop()
