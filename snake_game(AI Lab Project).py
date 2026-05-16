"""
╔══════════════════════════════════════════════════════════╗
║           🐍  SNAKE GAME  — Python + Tkinter             ║
║   • AI mode (A* pathfinding)  • Custom head photo        ║
║   • Bonus food after 100 pts  • Custom bonus picture     ║
╚══════════════════════════════════════════════════════════╝

Controls:
    Arrow Keys / WASD  — Move snake
    Space              — Pause / Resume
    R                  — Restart
    Escape             — Quit
"""

import sys, subprocess

# ── Auto-install Pillow if missing ───────────────────────────────────
try:
    from PIL import Image, ImageTk, ImageDraw
except ImportError:
    print("Installing Pillow...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pillow"])
    from PIL import Image, ImageTk, ImageDraw

import tkinter as tk
from tkinter import filedialog, messagebox
import random, heapq

# ─────────────────────────── CONSTANTS ──────────────────────────────
CELL      = 24          # each grid square = 24x24 pixels
COLS      = 28          # grid columns
ROWS      = 22          # grid rows
W         = COLS * CELL # canvas width  in pixels
H         = ROWS * CELL # canvas height in pixels
FPS_HUMAN = 130         # ms per frame (human player)
FPS_AI    = 60          # ms per frame (AI player — faster)

BONUS_THRESHOLD = 100         # score needed before bonus food can appear
BONUS_POINTS    = 20          # points awarded for eating bonus food
# Bonus food = 1/4 of the canvas box. Canvas = 28 cells wide. 28/4 = 7 cells.
# We use 6 cells (144px) as a clean even number that is clearly "one quarter" of the box.
BONUS_SIZE      = CELL * 6   # 144px — bonus food picture (≈ 1/4 of canvas width)

# Snake head sizes: normal = 2x cell (48px). During bonus = double that = 4x cell (96px).
HEAD_NORMAL = CELL * 2       # 48px — normal photo head size
HEAD_BONUS  = CELL * 4       # 96px — double size head when bonus food is on screen

# Colours (hex codes: #RRGGBB)
BG_COLOR     = "#0d1117"
GRID_COLOR   = "#161b22"
HEAD_COLOR   = "#58a6ff"
FOOD_COLOR   = "#f85149"
FOOD_GLOW    = "#ff7b72"
BONUS_COLOR  = "#e3b341"   # gold for bonus food
BONUS_GLOW   = "#ffd700"
SNAKE_COLOR  = "#3fb950"
SCORE_COLOR  = "#e6edf3"
AI_ON_COLOR  = "#58a6ff"
AI_OFF_COLOR = "#484f58"
PANEL_BG     = "#161b22"
BORDER_COLOR = "#30363d"

# Direction -> (dx, dy) movement pairs
DIRS     = {"Up": (0,-1), "Down": (0,1), "Left": (-1,0), "Right": (1,0)}
OPPOSITE = {"Up": "Down", "Down": "Up",  "Left": "Right", "Right": "Left"}


# ─────────────────────────── A* PATHFINDING ─────────────────────────
def astar(start, goal, blocked, cols, rows):
    """Find shortest path from start to goal avoiding blocked cells.
    Returns the first direction to take, or None if no path exists."""

    def heuristic(a, b):
        return abs(a[0]-b[0]) + abs(a[1]-b[1])   # Manhattan distance

    heap = [(heuristic(start, goal), 0, start, [])]
    seen = set()

    while heap:
        _, steps, pos, path = heapq.heappop(heap)
        if pos in seen:
            continue
        seen.add(pos)
        if pos == goal:
            return path[0] if path else None       # only need first step

        for dx, dy in [(0,-1),(0,1),(-1,0),(1,0)]:
            nx, ny = pos[0]+dx, pos[1]+dy
            nxt = (nx, ny)
            if 0 <= nx < cols and 0 <= ny < rows and nxt not in blocked and nxt not in seen:
                label = "Up" if dy==-1 else "Down" if dy==1 else "Left" if dx==-1 else "Right"
                new_path = path + [label] if not path else path
                heapq.heappush(heap, (steps+1+heuristic(nxt,goal), steps+1, nxt, new_path))
    return None


def flood_fill(start, blocked, cols, rows):
    """Count open cells reachable from start — used as AI safety check."""
    seen, queue = {start}, [start]
    while queue:
        next_q = []
        for cx, cy in queue:
            for dx, dy in [(0,-1),(0,1),(-1,0),(1,0)]:
                nb = (cx+dx, cy+dy)
                if 0 <= nb[0] < cols and 0 <= nb[1] < rows and nb not in blocked and nb not in seen:
                    seen.add(nb); next_q.append(nb)
        queue = next_q
    return len(seen)


# ─────────────────────────── GAME CLASS ─────────────────────────────
class SnakeGame:

    def __init__(self, root):
        self.root = root
        self.root.title("Snake — AI Edition")
        self.root.configure(bg=BG_COLOR)
        self.root.resizable(True, True)

        # Photo state
        self.head_path   = None    # file path of the loaded head image
        self.head_cache  = {}      # key like "normal_Right" -> ImageTk (pre-rotated, two sizes)
        self.use_photo   = False   # True = draw photo head

        self.bonus_img   = None    # PIL image for bonus food (48x48)
        self.bonus_tk    = None    # ImageTk version for canvas
        self.use_bonus_photo = False

        # Game state
        self.ai_mode  = False
        self.paused   = False
        self.after_id = None

        self._build_ui()
        self.root.bind("<KeyPress>", self._on_key)
        self.new_game()

    # ── BUILD UI ─────────────────────────────────────────────────────
    def _build_ui(self):
        top = tk.Frame(self.root, bg=PANEL_BG, pady=6)
        top.pack(fill=tk.X)

        # Left side: title + scores
        tk.Label(top, text="SNAKE", font=("Courier",15,"bold"),
                 fg=SNAKE_COLOR, bg=PANEL_BG).pack(side=tk.LEFT, padx=14)
        self.score_var = tk.StringVar(value="Score: 0")
        self.best_var  = tk.StringVar(value="Best: 0")
        tk.Label(top, textvariable=self.score_var, font=("Courier",12,"bold"),
                 fg=SCORE_COLOR, bg=PANEL_BG).pack(side=tk.LEFT, padx=14)
        tk.Label(top, textvariable=self.best_var, font=("Courier",11),
                 fg="#8b949e", bg=PANEL_BG).pack(side=tk.LEFT)

        # Helper to make buttons quickly
        def btn(text, cmd):
            return tk.Button(top, text=text, font=("Courier",10),
                             fg="white", bg="#21262d", relief=tk.FLAT,
                             padx=8, pady=2, cursor="hand2", command=cmd)

        # Right side: buttons
        self.ai_btn   = btn("AI: OFF",        self.toggle_ai)
        self.ai_btn.pack(side=tk.RIGHT, padx=4)

        self.head_btn = btn("Default Head",   self.toggle_head)
        self.head_btn.pack(side=tk.RIGHT, padx=2)

        btn("Load Head Photo",  self.load_head_photo).pack(side=tk.RIGHT, padx=4)
        btn("B.P.S.",           self.load_bonus_photo).pack(side=tk.RIGHT, padx=4)
        btn("Restart",          self.new_game).pack(side=tk.RIGHT, padx=4)

        self.pause_btn = btn("Pause",         self.toggle_pause)
        self.pause_btn.pack(side=tk.RIGHT, padx=4)

        # Game canvas (inside a thin border frame)
        frame = tk.Frame(self.root, bg=BORDER_COLOR, bd=1)
        frame.pack(padx=10, pady=(0,8))
        self.canvas = tk.Canvas(frame, width=W, height=H, bg=BG_COLOR, highlightthickness=0)
        self.canvas.pack()

        # Status bar at bottom
        self.status_var = tk.StringVar(value="SPACE=pause | R=restart | Load Head Photo | B.P.S.=bonus food picture")
        tk.Label(self.root, textvariable=self.status_var,
                 font=("Courier",9), fg="#484f58", bg=BG_COLOR).pack(pady=(0,6))

    # ── PHOTO HELPERS ─────────────────────────────────────────────────
    def _make_round_image(self, path, size):
        """Open an image file, resize to size x size, and crop it into a circle."""
        img  = Image.open(path).convert("RGBA").resize((size, size), Image.LANCZOS)
        mask = Image.new("L", (size, size), 0)               # all black (transparent)
        ImageDraw.Draw(mask).ellipse((0, 0, size-1, size-1), fill=255)  # white circle
        img.putalpha(mask)                                    # apply circle cutout
        return img

    def load_head_photo(self):
        """Let user pick an image to use as the snake's head."""
        path = filedialog.askopenfilename(title="Select Snake Head Image",
            filetypes=[("Images","*.png *.jpg *.jpeg *.bmp *.webp"),("All","*.*")])
        if not path: return
        try:
            # Store the original path so we can rebuild at different sizes
            self.head_path  = path
            self.head_cache = {}           # clear old cached rotations
            self._build_head_cache()       # build both normal + bonus size caches
            self.use_photo  = True
            self._update_head_btn()
            fname = path.replace("\\","/").split("/")[-1]
            self.status_var.set(f"Head photo loaded: {fname}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _build_head_cache(self):
        """Pre-rotate the head photo for all 4 directions, at TWO sizes:
           - 'normal_*'  : 48px (used during regular gameplay)
           - 'bonus_*'   : 96px (used when bonus food is on screen — double size)
        """
        if not hasattr(self, "head_path") or not self.head_path: return
        for size_label, size in [("normal", HEAD_NORMAL), ("bonus", HEAD_BONUS)]:
            img = self._make_round_image(self.head_path, size)
            for direction, angle in {"Right":0,"Down":90,"Left":180,"Up":270}.items():
                key = f"{size_label}_{direction}"
                self.head_cache[key] = ImageTk.PhotoImage(img.rotate(-angle, expand=False))

    def load_bonus_photo(self):
        """Let user pick an image to display as the bonus food square."""
        path = filedialog.askopenfilename(title="Select Bonus Food Image (B.P.S.)",
            filetypes=[("Images","*.png *.jpg *.jpeg *.bmp *.webp"),("All","*.*")])
        if not path: return
        try:
            # Square crop — no circular mask, the whole square is the food
            img = Image.open(path).convert("RGBA").resize((BONUS_SIZE, BONUS_SIZE), Image.LANCZOS)
            self.bonus_img       = img
            self.bonus_tk        = ImageTk.PhotoImage(img)
            self.use_bonus_photo = True
            fname = path.replace("\\","/").split("/")[-1]
            self.status_var.set(f"Bonus food photo loaded: {fname}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def toggle_head(self):
        """Switch between photo head and default drawn head."""
        if not getattr(self, "head_path", None):
            self.load_head_photo(); return
        self.use_photo = not self.use_photo
        self._update_head_btn()

    def _update_head_btn(self):
        """Keep button label in sync: show the opposite option."""
        self.head_btn.config(text="Default Head" if self.use_photo else "Photo Head")

    # ── GAME STATE ────────────────────────────────────────────────────
    def new_game(self):
        """Reset everything and start a fresh game."""
        if self.after_id:
            self.root.after_cancel(self.after_id)   # stop any pending tick
        cx, cy = COLS//2, ROWS//2
        self.snake      = [(cx,cy), (cx-1,cy), (cx-2,cy)]  # 3-cell snake, head first
        self.direction  = "Right"
        self.next_dir   = "Right"
        self.score      = 0
        self.high       = getattr(self, "high", 0)   # keep high score across restarts
        self.alive      = True
        self.paused     = False
        self.bonus_food         = None  # no bonus food at start
        self.next_bonus_at      = 100   # bonus spawns at 100, 200, 300 ...
        self.food               = self._place_food()
        self.score_var.set("Score: 0")
        self.tick()

    def _place_food(self):
        """Pick a random empty cell for normal food."""
        taken = set(self.snake)
        if self.bonus_food: taken.add(self.bonus_food)
        empty = [(x,y) for x in range(COLS) for y in range(ROWS) if (x,y) not in taken]
        return random.choice(empty) if empty else (1,1)

    def _in_bonus_zone(self, cell):
        """Return True if the given grid cell is inside the bonus food square.
        The square is BONUS_SIZE pixels wide (6 cells), centered on self.bonus_food."""
        bx, by = self.bonus_food
        half   = BONUS_SIZE // (2 * CELL)   # half-width in cells (= 3)
        # Top-left corner of the square in cell coordinates
        left  = bx - half + 1
        top   = by - half + 1
        right = left + BONUS_SIZE // CELL - 1
        bot   = top  + BONUS_SIZE // CELL - 1
        return left <= cell[0] <= right and top <= cell[1] <= bot

    def _maybe_spawn_bonus(self):
        """Spawn bonus food exactly when score hits a multiple of 100 (100, 200, 300 ...)
        and bonus food is not already on screen."""
        if self.score >= self.next_bonus_at and self.bonus_food is None:
            taken = set(self.snake) | {self.food}
            empty = [(x,y) for x in range(COLS) for y in range(ROWS) if (x,y) not in taken]
            if empty:
                self.bonus_food   = random.choice(empty)
                self.next_bonus_at += 100   # set next milestone: 200, 300, 400 ...

    # ── AI BRAIN ──────────────────────────────────────────────────────
    def _ai_move(self):
        """Decide the best direction for the AI snake to move."""
        head     = self.snake[0]
        body_set = set(self.snake[1:])

        # Prefer bonus food if it exists (more points!)
        target = self.bonus_food if self.bonus_food else self.food

        # Try to reach target using A*
        direction = astar(head, target, body_set, COLS, ROWS)
        if direction:
            dx, dy  = DIRS[direction]
            nxt     = (head[0]+dx, head[1]+dy)
            future  = set(self.snake[:-1])
            future.discard(nxt)
            # Only accept if enough open space after moving
            if flood_fill(nxt, future, COLS, ROWS) > len(self.snake) * 0.5:
                return direction

        # Fallback: follow own tail to stay alive
        direction = astar(head, self.snake[-1], body_set, COLS, ROWS)
        if direction: return direction

        # Last resort: pick neighbour with most open space
        best, best_space = None, -1
        for d, (dx,dy) in DIRS.items():
            nb = (head[0]+dx, head[1]+dy)
            if 0 <= nb[0] < COLS and 0 <= nb[1] < ROWS and nb not in body_set:
                space = flood_fill(nb, body_set|{nb}, COLS, ROWS)
                if space > best_space:
                    best_space, best = space, d
        return best or self.direction

    # ── GAME LOOP ─────────────────────────────────────────────────────
    def tick(self):
        """One game step: move snake, check collisions, eat food, redraw."""
        if not self.alive or self.paused: return

        # AI picks direction
        if self.ai_mode:
            move = self._ai_move()
            if move: self.next_dir = move

        # Apply direction (cannot reverse 180 degrees)
        if self.next_dir != OPPOSITE.get(self.direction, ""):
            self.direction = self.next_dir

        dx, dy   = DIRS[self.direction]
        hx, hy   = self.snake[0]
        new_head = (hx+dx, hy+dy)

        # Collision: wall
        if not (0 <= new_head[0] < COLS and 0 <= new_head[1] < ROWS):
            self._game_over(); return
        # Collision: self
        if new_head in set(self.snake):
            self._game_over(); return

        self.snake.insert(0, new_head)   # add new head

        if new_head == self.food:
            # Ate normal food
            self.score += 10
            self.food   = self._place_food()
            self._maybe_spawn_bonus()
        elif self.bonus_food and self._in_bonus_zone(new_head):
            # Snake head touched ANY part of the bonus square → collect it!
            self.score     += BONUS_POINTS
            self.bonus_food = None
            while self.next_bonus_at <= self.score:
                self.next_bonus_at += 100
        else:
            self.snake.pop()             # no food: remove tail so snake slides

        # Update score displays
        if self.score > self.high: self.high = self.score
        self.score_var.set(f"Score: {self.score}")
        self.best_var.set(f"Best: {self.high}")

        self._draw()
        delay = FPS_AI if self.ai_mode else FPS_HUMAN
        self.after_id = self.root.after(delay, self.tick)

    def _game_over(self):
        self.alive = False
        self._draw()
        self.canvas.create_text(W//2, H//2-18, text="GAME OVER",
            fill="#f85149", font=("Courier",28,"bold"))
        self.canvas.create_text(W//2, H//2+18,
            text=f"Score: {self.score}   Press R to restart",
            fill="#8b949e", font=("Courier",13))

    # ── DRAWING ───────────────────────────────────────────────────────
    def _draw(self):
        c = self.canvas
        c.delete("all")   # clear the canvas before redrawing

        # 1 — Grid background dots
        for x in range(0, W, CELL):
            for y in range(0, H, CELL):
                c.create_rectangle(x+CELL//2-1, y+CELL//2-1,
                                   x+CELL//2+1, y+CELL//2+1,
                                   fill=GRID_COLOR, outline="")

        # 2 — Normal food (small red glowing circle)
        fx, fy = self.food
        c.create_oval(fx*CELL+1,  fy*CELL+1,  (fx+1)*CELL-1, (fy+1)*CELL-1, fill=FOOD_GLOW, outline="")
        c.create_oval(fx*CELL+4,  fy*CELL+4,  (fx+1)*CELL-4, (fy+1)*CELL-4, fill=FOOD_COLOR, outline="")

        # 3 — Bonus food: large SQUARE (≈ 1/4 canvas), whole square is the hit zone
        if self.bonus_food:
            bx, by = self.bonus_food
            # Top-left pixel of the square (centered on the anchor cell)
            px = bx*CELL + CELL//2 - BONUS_SIZE//2
            py = by*CELL + CELL//2 - BONUS_SIZE//2
            if self.use_bonus_photo and self.bonus_tk:
                # Photo displayed as a square (no circle mask here)
                c.create_image(px, py, anchor=tk.NW, image=self.bonus_tk)
            else:
                # Default: gold square with a darker inner square + label
                c.create_rectangle(px, py, px+BONUS_SIZE, py+BONUS_SIZE,
                                   fill=BONUS_GLOW, outline="")
                c.create_rectangle(px+6, py+6, px+BONUS_SIZE-6, py+BONUS_SIZE-6,
                                   fill=BONUS_COLOR, outline="")
                c.create_text(px+BONUS_SIZE//2, py+BONUS_SIZE//2,
                              text=f"+{BONUS_POINTS}", fill="white", font=("Courier",14,"bold"))

        # 4 — Snake body (gradient: brighter near head, darker near tail)
        for i, (x, y) in enumerate(self.snake):
            if i == 0: continue   # head drawn separately
            ratio = 1 - (i / (len(self.snake)+1)) * 0.55
            r = int(0x3f * ratio); g = int(0xb9 * ratio); b = int(0x50 * ratio)
            color = f"#{r:02x}{g:02x}{b:02x}"
            pad   = 2 + (i / len(self.snake)) * 3
            c.create_rectangle(x*CELL+pad, y*CELL+pad,
                                (x+1)*CELL-pad, (y+1)*CELL-pad,
                                fill=color, outline="")

        # 5 — Snake head (photo or default drawn head)
        hx, hy = self.snake[0]
        bonus_active = self.bonus_food is not None  # True when bonus food is on screen

        if self.use_photo and self.head_cache:
            # Pick size: double (96px) when bonus food is active, normal (48px) otherwise
            size_label = "bonus" if bonus_active else "normal"
            head_size  = HEAD_BONUS  if bonus_active else HEAD_NORMAL  # 96 or 48 pixels
            cache_key  = f"{size_label}_{self.direction}"

            if cache_key in self.head_cache:
                offset = head_size // 2 - CELL // 2   # center the image over the head cell
                c.create_image(hx*CELL - offset, hy*CELL - offset,
                               anchor=tk.NW, image=self.head_cache[cache_key])
        else:
            # Default drawn head — also grows when bonus is active
            head_px = HEAD_BONUS if bonus_active else HEAD_NORMAL
            offset  = head_px // 2 - CELL // 2
            c.create_rectangle(hx*CELL-offset, hy*CELL-offset,
                                hx*CELL-offset+head_px, hy*CELL-offset+head_px,
                                fill=HEAD_COLOR, outline="")
            # Eyes (always near the leading edge)
            cx_px = hx*CELL + CELL//2   # pixel centre of head cell
            cy_px = hy*CELL + CELL//2
            if self.direction in ("Left","Right"):
                eyes = [(cx_px + head_px//4, cy_px - head_px//6),
                        (cx_px + head_px//4, cy_px + head_px//6)]
            else:
                eyes = [(cx_px - head_px//6, cy_px + head_px//4),
                        (cx_px + head_px//6, cy_px + head_px//4)]
            er = max(3, head_px // 10)  # eye radius scales with head size
            for ex, ey in eyes:
                c.create_oval(ex-er, ey-er, ex+er, ey+er, fill="white",  outline="")
                c.create_oval(ex-er//2, ey-er//2, ex+er//2, ey+er//2, fill="#0d1117", outline="")

        # 6 — AI badge
        if self.ai_mode:
            c.create_text(W-8, 10, text="AI ON", anchor=tk.NE,
                          fill=AI_ON_COLOR, font=("Courier",10,"bold"))

        # 7 — Bonus food active banner at bottom
        if self.bonus_food:
            c.create_rectangle(0, H-28, W, H, fill="#1a1000", outline="")
            c.create_text(W//2, H-14, fill=BONUS_GLOW, font=("Courier",10,"bold"),
                          text=f"BONUS FOOD ACTIVE! +{BONUS_POINTS} pts — grab it!")

        # 8 — Pause overlay
        if self.paused:
            c.create_rectangle(0, 0, W, H, fill="#0d111788", outline="")
            c.create_text(W//2, H//2, text="PAUSED",
                          fill="white", font=("Courier",22,"bold"))

    # ── KEYBOARD INPUT ────────────────────────────────────────────────
    def _on_key(self, event):
        k = event.keysym
        DIR_MAP = {
            "Up":"Up","w":"Up","W":"Up",
            "Down":"Down","s":"Down","S":"Down",
            "Left":"Left","a":"Left","A":"Left",
            "Right":"Right","d":"Right","D":"Right",
        }
        if k in DIR_MAP and not self.ai_mode:
            nd = DIR_MAP[k]
            if nd != OPPOSITE.get(self.direction, ""):
                self.next_dir = nd
            return
        if k in ("space","Return"):  self.toggle_pause()
        elif k in ("r","R"):         self.new_game()
        elif k == "Escape":          self.root.quit()

    # ── TOGGLE METHODS ────────────────────────────────────────────────
    def toggle_ai(self):
        self.ai_mode = not self.ai_mode
        self.ai_btn.config(text=f"AI: {'ON' if self.ai_mode else 'OFF'}",
                           bg=AI_ON_COLOR if self.ai_mode else AI_OFF_COLOR)
        self.status_var.set("AI mode ON" if self.ai_mode else "Manual mode")
        if self.alive and not self.paused:
            if self.after_id: self.root.after_cancel(self.after_id)
            self.tick()

    def toggle_pause(self):
        if not self.alive: return
        self.paused = not self.paused
        self.pause_btn.config(text="Resume" if self.paused else "Pause")
        self._draw()
        if not self.paused: self.tick()


# ─────────────────────────── MAIN ────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    root.focus_force()
    app = SnakeGame(root)
    root.mainloop()
