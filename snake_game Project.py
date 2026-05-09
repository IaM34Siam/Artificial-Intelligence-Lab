"""
╔══════════════════════════════════════════════════════════╗
║           🐍  SNAKE GAME  — Python + Tkinter             ║
║   • AI mode (A* pathfinding)  • Custom head photo        ║
║   • Works in VS Code (just run: python snake_game.py)    ║
╚══════════════════════════════════════════════════════════╝

Requirements:
    pip install pillow

Controls:
    Arrow Keys / WASD  — Move snake
    A                  — Toggle AI mode
    P                  — Insert custom head photo
    R                  — Restart
    Space              — Pause / Resume
    Escape             — Quit
"""

import sys
import subprocess

# ── Auto-install Pillow if missing ───────────────────────────────────
try:
    from PIL import Image, ImageTk, ImageDraw
except ImportError:
    print("Pillow not found — installing automatically...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pillow"])
    from PIL import Image, ImageTk, ImageDraw
    print("Pillow installed! Starting game...\n")

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import random
import heapq
import math

# ─────────────────────────── CONSTANTS ──────────────────────────────
CELL  = 24          # pixel size of each grid cell
COLS  = 28          # grid columns
ROWS  = 22          # grid rows
W     = COLS * CELL
H     = ROWS * CELL
FPS_HUMAN = 130     # ms between frames (human)
FPS_AI    = 60      # ms between frames (AI)

BG_COLOR        = "#0d1117"
GRID_COLOR      = "#161b22"
SNAKE_COLOR     = "#3fb950"
SNAKE_DARK      = "#2ea043"
HEAD_COLOR      = "#58a6ff"
FOOD_COLOR      = "#f85149"
FOOD_GLOW       = "#ff7b72"
SCORE_COLOR     = "#e6edf3"
AI_BADGE_ON     = "#58a6ff"
AI_BADGE_OFF    = "#484f58"
PANEL_BG        = "#161b22"
BORDER_COLOR    = "#30363d"

DIRS = {"Up": (0, -1), "Down": (0, 1), "Left": (-1, 0), "Right": (1, 0)}
OPPOSITE = {"Up": "Down", "Down": "Up", "Left": "Right", "Right": "Left"}

# ─────────────────────────── A* PATHFINDER ──────────────────────────
def astar(start, goal, blocked: set, cols, rows):
    """Return next direction toward goal, or None if unreachable."""
    def h(a, b):
        return abs(a[0]-b[0]) + abs(a[1]-b[1])

    open_heap = []
    heapq.heappush(open_heap, (h(start, goal), 0, start, []))
    visited = set()

    while open_heap:
        f, g, cur, path = heapq.heappop(open_heap)
        if cur in visited:
            continue
        visited.add(cur)
        if cur == goal:
            return path[0] if path else None

        for dx, dy in [(0,-1),(0,1),(-1,0),(1,0)]:
            nx, ny = cur[0]+dx, cur[1]+dy
            nxt = (nx, ny)
            if 0 <= nx < cols and 0 <= ny < rows and nxt not in blocked and nxt not in visited:
                label = ("Up" if dy==-1 else "Down" if dy==1 else
                         "Left" if dx==-1 else "Right")
                new_path = path + [label] if not path else path
                new_g = g + 1
                heapq.heappush(open_heap, (new_g + h(nxt, goal), new_g, nxt, new_path))
    return None


def flood_fill_count(start, blocked, cols, rows):
    """Count reachable cells from start (BFS)."""
    visited = {start}
    queue = [start]
    while queue:
        nxt_q = []
        for cx, cy in queue:
            for dx, dy in [(0,-1),(0,1),(-1,0),(1,0)]:
                nb = (cx+dx, cy+dy)
                if 0 <= nb[0] < cols and 0 <= nb[1] < rows and nb not in blocked and nb not in visited:
                    visited.add(nb)
                    nxt_q.append(nb)
        queue = nxt_q
    return len(visited)


# ─────────────────────────── GAME ENGINE ────────────────────────────
class SnakeGame:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("🐍 Snake — Project By Team Defaul7")
        self.root.configure(bg=BG_COLOR)
        self.root.resizable(True, True)   # allow maximize / minimize

        self.head_photo_img = None   # PIL image (resized to CELL×CELL)
        self.head_tk        = {}     # direction → ImageTk cache
        self.use_photo      = False
        self.ai_mode        = False
        self.paused         = False
        self.after_id       = None

        self._build_ui()
        self._bind_keys()
        self.new_game()

    # ── UI CONSTRUCTION ──────────────────────────────────────────────
    def _build_ui(self):
        # Top panel
        top = tk.Frame(self.root, bg=PANEL_BG, bd=0, pady=6)
        top.pack(fill=tk.X)

        tk.Label(top, text="🐍 SNAKE", font=("Courier", 15, "bold"),
                 fg=SNAKE_COLOR, bg=PANEL_BG).pack(side=tk.LEFT, padx=14)

        self.score_var = tk.StringVar(value="Score: 0")
        self.hi_var    = tk.StringVar(value="Best: 0")
        tk.Label(top, textvariable=self.score_var, font=("Courier", 12, "bold"),
                 fg=SCORE_COLOR, bg=PANEL_BG).pack(side=tk.LEFT, padx=18)
        tk.Label(top, textvariable=self.hi_var, font=("Courier", 11),
                 fg="#8b949e", bg=PANEL_BG).pack(side=tk.LEFT)

        # Right controls
        self.ai_btn  = tk.Button(top, text="AI: OFF", font=("Courier", 10, "bold"),
                                  fg="white", bg=AI_BADGE_OFF, relief=tk.FLAT,
                                  padx=8, pady=2, cursor="hand2",
                                  command=self.toggle_ai)
        self.ai_btn.pack(side=tk.RIGHT, padx=6)

        # Head toggle button (switches between photo and default)
        self.head_btn = tk.Button(top, text="👾 Default Head", font=("Courier", 10),
                                   fg="white", bg="#21262d", relief=tk.FLAT,
                                   padx=8, pady=2, cursor="hand2",
                                   command=self.toggle_head)
        self.head_btn.pack(side=tk.RIGHT, padx=2)

        tk.Button(top, text="📷 Load Photo", font=("Courier", 10),
                  fg="white", bg="#21262d", relief=tk.FLAT,
                  padx=8, pady=2, cursor="hand2",
                  command=self.load_photo).pack(side=tk.RIGHT, padx=4)

        tk.Button(top, text="↺ Restart", font=("Courier", 10),
                  fg="white", bg="#21262d", relief=tk.FLAT,
                  padx=8, pady=2, cursor="hand2",
                  command=self.new_game).pack(side=tk.RIGHT, padx=4)

        self.pause_btn = tk.Button(top, text="⏸ Pause", font=("Courier", 10),
                                   fg="white", bg="#21262d", relief=tk.FLAT,
                                   padx=8, pady=2, cursor="hand2",
                                   command=self.toggle_pause)
        self.pause_btn.pack(side=tk.RIGHT, padx=4)

        # Canvas
        cf = tk.Frame(self.root, bg=BORDER_COLOR, bd=1)
        cf.pack(padx=10, pady=(0,8))
        self.canvas = tk.Canvas(cf, width=W, height=H,
                                bg=BG_COLOR, highlightthickness=0)
        self.canvas.pack()

        # Status bar
        self.status_var = tk.StringVar(value="SPACE pause  |  A AI  |  📷 Load Photo  |  toggle head style with the head button")
        tk.Label(self.root, textvariable=self.status_var,
                 font=("Courier", 9), fg="#484f58", bg=BG_COLOR).pack(pady=(0,6))

    def _bind_keys(self):
        self.root.bind("<KeyPress>", self._on_key)

    # ── PHOTO LOADING ─────────────────────────────────────────────────
    def load_photo(self):
        path = filedialog.askopenfilename(
            title="Select Head Image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.gif *.bmp *.webp"), ("All", "*.*")]
        )
        if not path:
            return
        try:
            HEAD_SIZE = CELL * 2   # double the cell size for the photo head
            img = Image.open(path).convert("RGBA").resize((HEAD_SIZE, HEAD_SIZE), Image.LANCZOS)
            # make it circular
            mask = Image.new("L", (HEAD_SIZE, HEAD_SIZE), 0)
            ImageDraw.Draw(mask).ellipse((0, 0, HEAD_SIZE-1, HEAD_SIZE-1), fill=255)
            img.putalpha(mask)
            self.head_photo_img = img
            self.head_tk = {}   # clear cache
            self._build_photo_cache()
            fname = path.replace("\\", "/").split("/")[-1]
            # auto-switch to photo head after loading
            self.use_photo = True
            self._update_head_btn()
            self.status_var.set(f"✅ Photo loaded: {fname}  |  Click '👾 Default Head' to switch back")
        except Exception as e:
            messagebox.showerror("Image Error", str(e))

    def toggle_head(self):
        """Switch between custom photo head and default drawn head."""
        if self.head_photo_img is None:
            # No photo loaded yet — open file dialog
            self.status_var.set("No photo loaded yet — please select one first.")
            self.load_photo()
            return
        self.use_photo = not self.use_photo
        self._update_head_btn()
        mode = "📷 Photo head" if self.use_photo else "👾 Default head"
        self.status_var.set(f"Head style: {mode}")

    def _update_head_btn(self):
        """Keep the toggle button label in sync with current state."""
        if self.use_photo:
            self.head_btn.config(text="👾 Default Head", bg="#21262d")
        else:
            self.head_btn.config(text="📷 Photo Head",   bg="#21262d")

    def _build_photo_cache(self):
        if self.head_photo_img is None:
            return
        rotations = {"Right": 0, "Down": 90, "Left": 180, "Up": 270}
        for d, angle in rotations.items():
            self.head_tk[d] = ImageTk.PhotoImage(
                self.head_photo_img.rotate(-angle, expand=False))

    # ── GAME STATE ────────────────────────────────────────────────────
    def new_game(self):
        if self.after_id:
            self.root.after_cancel(self.after_id)
        cx, cy = COLS//2, ROWS//2
        self.snake    = [(cx, cy), (cx-1, cy), (cx-2, cy)]
        self.direction = "Right"
        self.next_dir  = "Right"
        self.score     = 0
        self.high      = getattr(self, "high", 0)
        self.alive     = True
        self.paused    = False
        self.food      = self._place_food()
        self.score_var.set("Score: 0")
        self.tick()

    def _place_food(self):
        occupied = set(self.snake)
        empty = [(x, y) for x in range(COLS) for y in range(ROWS) if (x,y) not in occupied]
        return random.choice(empty) if empty else (0, 0)

    # ── AI BRAIN ──────────────────────────────────────────────────────
    def _ai_move(self):
        head = self.snake[0]
        body_set = set(self.snake[1:])   # exclude head

        # Try A* to food
        direction = astar(head, self.food, body_set, COLS, ROWS)

        if direction:
            # Safety check: after moving, can we still reach tail?
            dx, dy = DIRS[direction]
            nxt = (head[0]+dx, head[1]+dy)
            future_body = set(self.snake[:-1])  # tail will free up
            future_body.discard(nxt)
            tail = self.snake[-1]
            reachable = flood_fill_count(nxt, future_body, COLS, ROWS)
            # Accept if enough space
            if reachable > len(self.snake) * 0.5:
                return direction

        # Fallback: chase tail (survival mode)
        tail = self.snake[-1]
        direction = astar(head, tail, body_set, COLS, ROWS)
        if direction:
            return direction

        # Last resort: pick safest open neighbor
        best = None
        best_space = -1
        for d, (dx, dy) in DIRS.items():
            nx, ny = head[0]+dx, head[1]+dy
            nb = (nx, ny)
            if 0 <= nx < COLS and 0 <= ny < ROWS and nb not in body_set:
                space = flood_fill_count(nb, body_set | {nb}, COLS, ROWS)
                if space > best_space:
                    best_space = space
                    best = d
        return best or self.direction   # if truly stuck, keep going

    # ── GAME LOOP ─────────────────────────────────────────────────────
    def tick(self):
        if not self.alive or self.paused:
            return

        if self.ai_mode:
            move = self._ai_move()
            if move:
                self.next_dir = move

        # Prevent 180°
        if self.next_dir != OPPOSITE.get(self.direction, ""):
            self.direction = self.next_dir

        dx, dy = DIRS[self.direction]
        hx, hy = self.snake[0]
        new_head = (hx+dx, hy+dy)

        # Wall collision
        if not (0 <= new_head[0] < COLS and 0 <= new_head[1] < ROWS):
            self._game_over(); return
        # Self collision
        if new_head in set(self.snake):
            self._game_over(); return

        self.snake.insert(0, new_head)
        if new_head == self.food:
            self.score += 10
            if self.score > self.high:
                self.high = self.score
            self.score_var.set(f"Score: {self.score}")
            self.hi_var.set(f"Best: {self.high}")
            self.food = self._place_food()
        else:
            self.snake.pop()

        self._draw()
        delay = FPS_AI if self.ai_mode else FPS_HUMAN
        self.after_id = self.root.after(delay, self.tick)

    def _game_over(self):
        self.alive = False
        self._draw()
        self.canvas.create_text(
            W//2, H//2 - 18,
            text="GAME OVER", fill="#f85149",
            font=("Courier", 28, "bold"), tags="overlay")
        self.canvas.create_text(
            W//2, H//2 + 18,
            text=f"Score: {self.score}   Press R to restart",
            fill="#8b949e", font=("Courier", 13), tags="overlay")

    # ── DRAWING ───────────────────────────────────────────────────────
    def _draw(self):
        c = self.canvas
        c.delete("all")

        # Grid dots
        for x in range(0, W, CELL):
            for y in range(0, H, CELL):
                c.create_rectangle(x+CELL//2-1, y+CELL//2-1,
                                   x+CELL//2+1, y+CELL//2+1,
                                   fill=GRID_COLOR, outline="")

        # Food — pulsing circle
        fx, fy = self.food
        pad = 3
        c.create_oval(fx*CELL+pad-2, fy*CELL+pad-2,
                      (fx+1)*CELL-pad+2, (fy+1)*CELL-pad+2,
                      fill=FOOD_GLOW, outline="", tags="food")
        c.create_oval(fx*CELL+pad, fy*CELL+pad,
                      (fx+1)*CELL-pad, (fy+1)*CELL-pad,
                      fill=FOOD_COLOR, outline="")

        # Snake body
        for i, (x, y) in enumerate(self.snake):
            if i == 0:
                continue   # head drawn separately
            ratio = 1 - (i / (len(self.snake)+1)) * 0.55
            r = int(int("3f", 16) * ratio)
            g = int(int("b9", 16) * ratio)
            b = int(int("50", 16) * ratio)
            color = f"#{r:02x}{g:02x}{b:02x}"
            pad = 2 + (i / len(self.snake)) * 3
            c.create_rectangle(
                x*CELL+pad, y*CELL+pad,
                (x+1)*CELL-pad, (y+1)*CELL-pad,
                fill=color, outline="", tags="snake")

        # Snake head
        hx, hy = self.snake[0]
        if self.use_photo and self.head_photo_img and self.direction in self.head_tk:
            # Draw double-size photo centered on the head cell
            offset = CELL // 2          # half a cell so it's centered
            c.create_image(hx*CELL - offset, hy*CELL - offset,
                           anchor=tk.NW,
                           image=self.head_tk[self.direction])
        else:
            c.create_rectangle(
                hx*CELL+1, hy*CELL+1,
                (hx+1)*CELL-1, (hy+1)*CELL-1,
                fill=HEAD_COLOR, outline="", tags="head")
            # Eyes
            ex, ey = (hx+1)*CELL-5, hy*CELL+6
            ex2, ey2 = (hx+1)*CELL-5, hy*CELL+14
            if self.direction in ("Up", "Down"):
                ex,  ey  = hx*CELL+6,  (hy+1)*CELL-5
                ex2, ey2 = hx*CELL+14, (hy+1)*CELL-5
            c.create_oval(ex-3, ey-3, ex+3, ey+3, fill="white", outline="")
            c.create_oval(ex2-3, ey2-3, ex2+3, ey2+3, fill="white", outline="")
            c.create_oval(ex-1, ey-1, ex+1, ey+1, fill="#0d1117", outline="")
            c.create_oval(ex2-1, ey2-1, ex2+1, ey2+1, fill="#0d1117", outline="")

        # AI badge overlay on canvas
        badge_text = "🤖 AI ON" if self.ai_mode else ""
        if badge_text:
            c.create_text(W-8, 10, text=badge_text, anchor=tk.NE,
                          fill=AI_BADGE_ON, font=("Courier", 10, "bold"))

        # Pause overlay
        if self.paused:
            c.create_rectangle(0, 0, W, H, fill="#0d111799", outline="")
            c.create_text(W//2, H//2, text="⏸  PAUSED",
                          fill="white", font=("Courier", 22, "bold"))

    # ── INPUT ─────────────────────────────────────────────────────────
    def _on_key(self, event):
        k = event.keysym
        DIR_MAP = {
            "Up": "Up",    "w": "Up",    "W": "Up",
            "Down": "Down","s": "Down",  "S": "Down",
            "Left": "Left","a": "Left",  "A": "Left",
            "Right": "Right","d": "Right","D": "Right",
        }
        if k in DIR_MAP and not self.ai_mode:
            nd = DIR_MAP[k]
            if nd != OPPOSITE.get(self.direction, ""):
                self.next_dir = nd
            return

        if k in ("space", "Return"):
            self.toggle_pause()
        elif k == "r" or k == "R":
            self.new_game()
        elif k == "Escape":
            self.root.quit()
        elif k == "p" or k == "P":
            self.load_photo()
        elif k == "i" or k == "I":        # toggle AI via keyboard too
            self.toggle_ai()

    def toggle_ai(self):
        self.ai_mode = not self.ai_mode
        self.ai_btn.config(
            text=f"AI: {'ON' if self.ai_mode else 'OFF'}",
            bg=AI_BADGE_ON if self.ai_mode else AI_BADGE_OFF)
        mode = "🤖 AI controlling snake" if self.ai_mode else "🕹 Manual mode"
        self.status_var.set(mode)
        if self.alive and not self.paused:
            if self.after_id:
                self.root.after_cancel(self.after_id)
            self.tick()

    def toggle_pause(self):
        if not self.alive:
            return
        self.paused = not self.paused
        self.pause_btn.config(text="▶ Resume" if self.paused else "⏸ Pause")
        self._draw()
        if not self.paused:
            self.tick()


# ─────────────────────────── MAIN ────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    root.focus_force()
    app = SnakeGame(root)
    root.mainloop()
