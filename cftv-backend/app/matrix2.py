import asyncio
import threading
import json
import logging
import base64
import io
import tkinter as tk
from PIL import Image, ImageTk
import websockets

# ================= CONFIG =================
WS_URL = "ws://localhost:9001"
MAX_CAMERAS = 64
CAMERA_IDS = [f"cam{i+1}" for i in range(MAX_CAMERAS)]
# =========================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

class VastMatrixTk:
    def __init__(self, root):
        self.root = root
        self.root.title("VAST Matrix - Tkinter")
        self.root.geometry("1280x800")
        self.root.configure(bg="black")

        self.grid_size = 2
        self.labels = []
        self.last_images = {}

        self._build_ui()
        self._init_grid()
        self._start_ws()

    # ---------------- UI ----------------
    def _build_ui(self):
        top = tk.Frame(self.root, bg="#111")
        top.pack(fill="x")

        for n in range(1, 9):
            tk.Button(
                top,
                text=f"{n}x{n}",
                width=5,
                command=lambda x=n: self.set_grid(x)
            ).pack(side="left", padx=2, pady=2)

        self.grid_frame = tk.Frame(self.root, bg="black")
        self.grid_frame.pack(fill="both", expand=True)

    def _init_grid(self):
        for i in range(MAX_CAMERAS):
            lbl = tk.Label(
                self.grid_frame,
                bg="black",
                fg="white",
                text="Aguardando...",
                compound="center"
            )
            self.labels.append(lbl)

        self._apply_grid()

    def _apply_grid(self):
        for w in self.grid_frame.winfo_children():
            w.grid_forget()

        size = self.grid_size
        for i in range(size * size):
            r, c = divmod(i, size)
            lbl = self.labels[i]
            lbl.grid(row=r, column=c, sticky="nsew", padx=1, pady=1)

        for i in range(size):
            self.grid_frame.rowconfigure(i, weight=1)
            self.grid_frame.columnconfigure(i, weight=1)

        logging.info(f"🔲 Grid {size}x{size}")

    def set_grid(self, size):
        self.grid_size = size
        self.root.after(0, self._apply_grid)

    # ---------------- WS ----------------
    def _start_ws(self):
        threading.Thread(
            target=lambda: asyncio.run(self._ws_loop()),
            daemon=True
        ).start()

    async def _ws_loop(self):
        while True:
            try:
                logging.info("🔌 Conectando WS...")
                async with websockets.connect(
                    WS_URL,
                    ping_interval=20,
                    ping_timeout=20,
                    max_size=None
                ) as ws:
                    logging.info("✅ WS conectado")

                    for cam in CAMERA_IDS:
                        await ws.send(json.dumps({
                            "action": "subscribe",
                            "cameraId": cam
                        }))
                        logging.info(f"📡 subscribe {cam}")

                    async for msg in ws:
                        if isinstance(msg, str):
                            self._handle_text(msg)

            except Exception as e:
                logging.error(f"WS erro: {e}")
                await asyncio.sleep(2)

    # ---------------- FRAME ----------------
    def _handle_text(self, msg):
        try:
            data = json.loads(msg)

            if "frame" not in data:
                return

            cam_id = data.get("cameraId", "unknown")
            frame_b64 = data["frame"]

            img_bytes = base64.b64decode(frame_b64)
            img = Image.open(io.BytesIO(img_bytes))

            self.root.after(0, self._render_frame, cam_id, img)

        except Exception as e:
            logging.error(f"Erro frame JSON: {e}")

    def _render_frame(self, cam_id, img):
        size = self.grid_size
        w = self.grid_frame.winfo_width() // size
        h = self.grid_frame.winfo_height() // size
        if w <= 0 or h <= 0:
            return

        index = CAMERA_IDS.index(cam_id) if cam_id in CAMERA_IDS else 0
        if index >= size * size:
            return

        img = img.resize((w, h))
        tk_img = ImageTk.PhotoImage(img)

        lbl = self.labels[index]
        lbl.configure(image=tk_img, text="")
        lbl.image = tk_img  # 🔴 manter referência

# ---------------- MAIN ----------------
if __name__ == "__main__":
    root = tk.Tk()
    app = VastMatrixTk(root)
    root.mainloop()
