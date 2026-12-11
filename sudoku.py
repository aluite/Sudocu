#!/usr/bin/env python3
"""Судоку (tkinter): темы, заметки, подсказки, пауза и сохранение партии."""
import json
import os
import random
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox

DIFFICULTY = {"Лёгкий": 40, "Средний": 32, "Сложный": 26, "Эксперт": 23}
MAX_HINTS = 3
CELL = 56
M = 14                      # отступ доски от края холста
SIZE = CELL * 9
SAVE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "sudoku_save.json")

LIGHT = dict(
    bg="#f3f5fb", board="#ffffff", line="#d9deec", thick="#2b3252",
    sel="#c9d8ff", peer="#eef2fc", same="#dbe5ff",
    given="#1d2342", user="#3558e0", hint="#1a9a68",
    err_bg="#fde4e4", err="#d94452", note="#7f88a8", muted="#7a829e",
    btn="#e4e8f4", btn_hover="#d6dcee", btn_fg="#2b3252", btn_dis="#a2a9c3",
    accent="#3558e0", accent_hover="#2a47b8", accent_fg="#ffffff",
)
DARK = dict(
    bg="#14182a", board="#1e2338", line="#323a5a", thick="#8f9cdb",
    sel="#34428f", peer="#262d4a", same="#2e3a7c",
    given="#eceffa", user="#86a2ff", hint="#4fd6a3",
    err_bg="#4d2333", err="#ff7d8a", note="#8089ae", muted="#8a93b8",
    btn="#2a3050", btn_hover="#363e66", btn_fg="#eceffa", btn_dis="#5a6285",
    accent="#5b7cff", accent_hover="#7a95ff", accent_fg="#ffffff",
)


# ---------- Логика ----------
def candidates(g, r, c):
    used = set(g[r]) | {g[i][c] for i in range(9)}
    br, bc = r // 3 * 3, c // 3 * 3
    used |= {g[i][j] for i in range(br, br + 3) for j in range(bc, bc + 3)}
    return [d for d in range(1, 10) if d not in used]


def best_cell(g):
    """Пустая клетка с наименьшим числом кандидатов."""
    best, best_c = None, None
    for r in range(9):
        for c in range(9):
            if g[r][c] == 0:
                cand = candidates(g, r, c)
                if best is None or len(cand) < len(best_c):
                    best, best_c = (r, c), cand
                    if len(cand) <= 1:
                        return best, best_c
    return best, best_c


def fill(g):
    pos, cand = best_cell(g)
    if pos is None:
        return True
    r, c = pos
    random.shuffle(cand)
    for d in cand:
        g[r][c] = d
        if fill(g):
            return True
    g[r][c] = 0
    return False


def count_solutions(g, limit=2):
    pos, cand = best_cell(g)
    if pos is None:
        return 1
    r, c = pos
    total = 0
    for d in cand:
        g[r][c] = d
        total += count_solutions(g, limit)
        g[r][c] = 0
        if total >= limit:
            break
    return total


def generate(clues):
    solution = [[0] * 9 for _ in range(9)]
    fill(solution)
    puzzle = [row[:] for row in solution]
    cells = [(r, c) for r in range(9) for c in range(9)]
    random.shuffle(cells)
    left = 81
    for r, c in cells:
        if left <= clues:
            break
        saved = puzzle[r][c]
        puzzle[r][c] = 0
        if count_solutions([row[:] for row in puzzle]) != 1:
            puzzle[r][c] = saved
        else:
            left -= 1
    return puzzle, solution


# ---------- Проверка сохранённых данных ----------
def _grid(g, allow_zero):
    ok = isinstance(g, list) and len(g) == 9
    for row in g if ok else []:
        ok = ok and isinstance(row, list) and len(row) == 9 and all(
            isinstance(v, int) and (0 if allow_zero else 1) <= v <= 9 for v in row)
    if not ok:
        raise ValueError("bad grid")
    return [row[:] for row in g]


def parse_game(game):
    """Проверяет словарь партии из файла; бросает исключение, если он повреждён."""
    level = game["level"]
    if level not in DIFFICULTY:
        raise ValueError("bad level")
    puzzle = _grid(game["puzzle"], True)
    solution = _grid(game["solution"], False)
    board = _grid(game["board"], True)
    for r in range(9):
        for c in range(9):
            if puzzle[r][c] and (puzzle[r][c] != solution[r][c]
                                 or board[r][c] != puzzle[r][c]):
                raise ValueError("puzzle mismatch")
    notes = [[set(int(d) for d in cell if 1 <= int(d) <= 9) for cell in row]
             for row in game["notes"]]
    if len(notes) != 9 or any(len(row) != 9 for row in notes):
        raise ValueError("bad notes")
    hinted = {(int(r), int(c)) for r, c in game["hinted"]
              if 0 <= int(r) < 9 and 0 <= int(c) < 9}
    hints_left = max(0, min(MAX_HINTS, int(game["hints_left"])))
    seconds = max(0, int(game["seconds"]))
    if board == solution:
        raise ValueError("already solved")
    return dict(level=level, puzzle=puzzle, solution=solution, board=board,
                notes=notes, hinted=hinted, hints_left=hints_left,
                seconds=seconds)


# ---------- Виджеты ----------
def pick_font(root):
    families = set(tkfont.families(root))
    for name in ("Segoe UI", "Inter", "Helvetica Neue", "Ubuntu", "Noto Sans",
                 "DejaVu Sans", "Arial"):
        if name in families:
            return name
    return "Helvetica"


def round_rect(cv, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return cv.create_polygon(pts, smooth=True, **kw)


class FlatButton(tk.Label):
    """Плоская кнопка с эффектом наведения."""

    def __init__(self, master, app, text, command, kind="normal",
                 font=None, padx=14, pady=8, width=None):
        opts = {"width": width} if width else {}
        super().__init__(master, text=text, font=font, padx=padx, pady=pady,
                         cursor="hand2", **opts)
        self.app, self.command, self.kind = app, command, kind
        self.selected = False
        self.disabled = False
        self.hover = False
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<Button-1>", self._click)

    def _set_hover(self, value):
        self.hover = value
        self.restyle()

    def _click(self, _event):
        if not self.disabled:
            self.command()

    def restyle(self):
        t = self.app.t
        if self.disabled:
            bg, fg, cur = t["btn"], t["btn_dis"], "arrow"
        elif self.kind == "accent" or self.selected:
            bg = t["accent_hover"] if self.hover else t["accent"]
            fg, cur = t["accent_fg"], "hand2"
        else:
            bg = t["btn_hover"] if self.hover else t["btn"]
            fg, cur = t["btn_fg"], "hand2"
        self.config(bg=bg, fg=fg, cursor=cur)


# ---------- Приложение ----------
class SudokuApp:
    def __init__(self, root):
        self.root = root
        root.title("Судоку")
        root.resizable(False, False)
        self.t = LIGHT
        self.dark = False

        fam = pick_font(root)
        self.f_title = (fam, 20, "bold")
        self.f_timer = (fam, 28, "bold")
        self.f_ui = (fam, 11, "bold")
        self.f_small = (fam, 10)
        self.f_pad = (fam, 15, "bold")
        self.f_given = (fam, 22, "bold")
        self.f_user = (fam, 22)
        self.f_note = (fam, 8)
        self.f_pause = (fam, 30, "bold")

        self.level = "Средний"
        self.notes_mode = False
        self.paused = False
        self.won = False
        self.sel = None
        self.show_errors = False
        self.hints_left = MAX_HINTS
        self.tick_id = None
        self.running = False
        self.seconds = 0
        self.frames, self.buttons, self.captions = [], [], []

        self.build_ui()
        loaded = self.load()
        self.apply_theme()
        if loaded:
            self.after_load()
        else:
            self.new_game()
        root.protocol("WM_DELETE_WINDOW", self.on_close)

    # --- построение интерфейса ---
    def frame(self, parent, **pack):
        f = tk.Frame(parent)
        f.pack(**pack)
        self.frames.append(f)
        return f

    def button(self, parent, text, command, **kw):
        b = FlatButton(parent, self, text, command, **kw)
        self.buttons.append(b)
        return b

    def caption(self, parent, text):
        lbl = tk.Label(parent, text=text, font=self.f_small, anchor="w")
        lbl.pack(fill="x", pady=(12, 3))
        self.captions.append(lbl)

    def build_ui(self):
        outer = self.frame(self.root, padx=18, pady=14)
        head = self.frame(outer, fill="x")
        self.title_lbl = tk.Label(head, text="Судоку", font=self.f_title)
        self.title_lbl.pack(side="left")

        body = self.frame(outer, fill="x", pady=(8, 0))
        left = self.frame(body, side="left")
        right = self.frame(body, side="left", fill="y", padx=(18, 0))

        # левая часть: доска, строка состояния, цифровая панель
        w = SIZE + 2 * M
        self.canvas = tk.Canvas(left, width=w, height=w, highlightthickness=0)
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self.on_click)
        self.root.bind("<Key>", self.on_key)

        self.status_lbl = tk.Label(left, text="", font=self.f_small, anchor="w",
                                   justify="left", wraplength=w, height=2)
        self.status_lbl.pack(fill="x", pady=(4, 2))

        pad = self.frame(left, fill="x")
        self.pad_btns = {}
        for d in range(1, 10):
            b = self.button(pad, str(d), lambda d=d: self.set_digit(d),
                            font=self.f_pad, padx=0, pady=8)
            b.pack(side="left", expand=True, fill="x", padx=2)
            self.pad_btns[d] = b

        # правая панель: таймер, уровни, действия, управление партией
        self.timer_lbl = tk.Label(right, text="00:00", font=self.f_timer)
        self.timer_lbl.pack(fill="x", pady=(0, 2))

        self.caption(right, "Уровень")
        self.level_btns = {}
        for name in DIFFICULTY:
            b = self.button(right, name, lambda n=name: self.request_new(n),
                            font=self.f_ui, pady=6, width=15)
            b.pack(fill="x", pady=2)
            self.level_btns[name] = b

        self.caption(right, "Ход игры")
        self.notes_btn = self.button(right, "Заметки", self.toggle_notes,
                                     font=self.f_ui, pady=6, width=15)
        self.erase_btn = self.button(right, "Стереть", self.erase,
                                     font=self.f_ui, pady=6, width=15)
        self.hint_btn = self.button(right, "Подсказка", self.hint,
                                    font=self.f_ui, pady=6, width=15)
        self.check_btn = self.button(right, "Проверить", self.check,
                                     font=self.f_ui, pady=6, width=15)
        for b in (self.notes_btn, self.erase_btn, self.hint_btn, self.check_btn):
            b.pack(fill="x", pady=2)

        self.caption(right, "Партия")
        self.pause_btn = self.button(right, "Пауза", self.toggle_pause,
                                     font=self.f_ui, pady=6, width=15)
        self.save_btn = self.button(right, "Сохранить",
                                    lambda: self.save(announce=True),
                                    font=self.f_ui, pady=6, width=15)
        self.new_btn = self.button(right, "Новая игра",
                                   lambda: self.request_new(self.level),
                                   kind="accent", font=self.f_ui, pady=6, width=15)
        self.theme_btn = self.button(right, "Тема", self.toggle_theme,
                                     font=self.f_small, pady=4, width=15)
        for b in (self.pause_btn, self.save_btn, self.new_btn):
            b.pack(fill="x", pady=2)
        self.theme_btn.pack(fill="x", pady=(14, 0))

    # --- темы ---
    def apply_theme(self):
        t = self.t
        self.root.config(bg=t["bg"])
        for f in self.frames:
            f.config(bg=t["bg"])
        self.canvas.config(bg=t["bg"])
        self.title_lbl.config(bg=t["bg"], fg=t["given"])
        self.timer_lbl.config(bg=t["bg"], fg=t["accent"])
        self.status_lbl.config(bg=t["bg"], fg=t["muted"])
        for lbl in self.captions:
            lbl.config(bg=t["bg"], fg=t["muted"])
        self.refresh_buttons()
        if hasattr(self, "board"):
            self.draw()

    def toggle_theme(self):
        self.dark = not self.dark
        self.t = DARK if self.dark else LIGHT
        self.apply_theme()
        self.save()

    def refresh_buttons(self):
        board = getattr(self, "board", None)
        locked = self.paused or self.won
        for name, b in self.level_btns.items():
            b.selected = (name == self.level)
        self.notes_btn.selected = self.notes_mode
        self.pause_btn.selected = self.paused
        self.pause_btn.config(text="Продолжить" if self.paused else "Пауза")
        self.hint_btn.config(text=f"Подсказка · {self.hints_left}")
        for b in (self.notes_btn, self.erase_btn, self.check_btn):
            b.disabled = locked
        self.hint_btn.disabled = locked or self.hints_left <= 0
        self.pause_btn.disabled = self.won
        self.save_btn.disabled = self.won
        for d, b in self.pad_btns.items():
            full = board is not None and sum(row.count(d) for row in board) >= 9
            b.disabled = locked or full
        for b in self.buttons:
            b.restyle()

    # --- новая игра ---
    def request_new(self, level):
        in_progress = (hasattr(self, "board") and not self.won
                       and self.board != self.puzzle)
        if in_progress and not messagebox.askyesno(
                "Новая игра", "Текущая партия не закончена. Начать новую?\n"
                              "Сохранённый прогресс будет потерян."):
            return
        self.level = level
        self.new_game()

    def new_game(self):
        self.status("Создаю головоломку…")
        self.root.config(cursor="watch")
        self.root.update_idletasks()
        self.puzzle, self.solution = generate(DIFFICULTY[self.level])
        self.root.config(cursor="")
        self.board = [row[:] for row in self.puzzle]
        self.notes = [[set() for _ in range(9)] for _ in range(9)]
        self.hinted = set()
        self.hints_left = MAX_HINTS
        self.sel = None
        self.show_errors = False
        self.won = False
        self.paused = False
        self.start_timer()
        self.status("Выберите клетку и введите цифру. N — заметки, H — подсказка, "
                    "Пробел — пауза.")
        self.refresh_buttons()
        self.draw()
        self.save()

    def status(self, text):
        self.status_lbl.config(text=text)

    # --- таймер и пауза ---
    def fmt_time(self):
        return f"{self.seconds // 60:02d}:{self.seconds % 60:02d}"

    def cancel_tick(self):
        if self.tick_id is not None:
            self.root.after_cancel(self.tick_id)
            self.tick_id = None

    def schedule_tick(self):
        self.cancel_tick()
        self.tick_id = self.root.after(1000, self.tick)

    def start_timer(self):
        self.seconds = 0
        self.running = True
        self.timer_lbl.config(text=self.fmt_time())
        self.schedule_tick()

    def tick(self):
        if self.running:
            self.seconds += 1
            self.timer_lbl.config(text=self.fmt_time())
            if self.seconds % 15 == 0:
                self.save()
            self.schedule_tick()

    def toggle_pause(self):
        if self.won:
            return
        if self.paused:
            self.paused = False
            self.running = True
            self.schedule_tick()
            self.status("Игра продолжается.")
        else:
            self.paused = True
            self.running = False
            self.cancel_tick()
            self.status("Пауза. Нажмите «Продолжить» или пробел.")
            self.save()
        self.refresh_buttons()
        self.draw()

    # --- сохранение и загрузка ---
    def snapshot(self):
        return {
            "level": self.level,
            "puzzle": self.puzzle,
            "solution": self.solution,
            "board": self.board,
            "notes": [[sorted(s) for s in row] for row in self.notes],
            "hinted": sorted([r, c] for r, c in self.hinted),
            "hints_left": self.hints_left,
            "seconds": self.seconds,
        }

    def save(self, announce=False):
        in_game = hasattr(self, "board") and not self.won
        data = {"dark": self.dark, "level": self.level,
                "game": self.snapshot() if in_game else None}
        try:
            tmp = SAVE_PATH + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            os.replace(tmp, SAVE_PATH)
        except OSError as e:
            if announce:
                self.status(f"Не удалось сохранить: {e}")
            return
        if announce:
            self.status("Игра сохранена. При следующем запуске она откроется "
                        "на паузе.")

    def load(self):
        """Читает файл сохранения. True, если удалось восстановить партию."""
        try:
            with open(SAVE_PATH, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return False
        try:
            self.dark = bool(data.get("dark", False))
            self.t = DARK if self.dark else LIGHT
            if data.get("level") in DIFFICULTY:
                self.level = data["level"]
            game = data.get("game")
            if not game:
                return False
            g = parse_game(game)
        except (KeyError, TypeError, ValueError, AttributeError):
            return False
        self.level = g["level"]
        self.puzzle, self.solution, self.board = g["puzzle"], g["solution"], g["board"]
        self.notes, self.hinted = g["notes"], g["hinted"]
        self.hints_left, self.seconds = g["hints_left"], g["seconds"]
        self.paused = True
        return True

    def after_load(self):
        self.sel = None
        self.show_errors = False
        self.won = False
        self.paused = True        # сохранённая партия открывается на паузе
        self.running = False
        self.timer_lbl.config(text=self.fmt_time())
        self.status("Сохранённая партия загружена. Нажмите «Продолжить» или пробел.")
        self.refresh_buttons()
        self.draw()

    def on_close(self):
        self.save()
        self.root.destroy()

    # --- ввод ---
    def editable(self, r, c):
        return self.puzzle[r][c] == 0 and (r, c) not in self.hinted

    def on_click(self, e):
        if self.paused:
            return
        r, c = (e.y - M) // CELL, (e.x - M) // CELL
        if 0 <= r < 9 and 0 <= c < 9:
            self.sel = (r, c)
            self.show_candidates()
            self.draw()

    def on_key(self, e):
        if e.keysym == "space" or e.keysym.lower() == "p":
            self.toggle_pause()
            return
        if self.paused:
            return
        moves = {"Up": (-1, 0), "Down": (1, 0), "Left": (0, -1), "Right": (0, 1)}
        if e.keysym in moves and self.sel:
            dr, dc = moves[e.keysym]
            self.sel = ((self.sel[0] + dr) % 9, (self.sel[1] + dc) % 9)
            self.show_candidates()
            self.draw()
        elif e.char and e.char in "123456789":
            self.set_digit(int(e.char))
        elif e.keysym in ("BackSpace", "Delete", "0"):
            self.erase()
        elif e.keysym.lower() == "n":
            self.toggle_notes()
        elif e.keysym.lower() == "h":
            self.hint()

    def toggle_notes(self):
        if self.paused or self.won:
            return
        self.notes_mode = not self.notes_mode
        self.refresh_buttons()

    def set_digit(self, d):
        if self.won or self.paused or not self.sel:
            return
        r, c = self.sel
        if not self.editable(r, c):
            return
        self.show_errors = False
        if self.notes_mode:
            if self.board[r][c] == 0:
                self.notes[r][c] ^= {d}
        else:
            self.board[r][c] = d
            self.notes[r][c].clear()
            self.clean_peer_notes(r, c, d)
            self.show_candidates()
            if self.board == self.solution:
                self.finish()
                return
        self.refresh_buttons()
        self.draw()
        self.save()

    def erase(self):
        if self.won or self.paused or not self.sel:
            return
        r, c = self.sel
        if self.editable(r, c):
            self.board[r][c] = 0
            self.notes[r][c].clear()
            self.show_errors = False
            self.show_candidates()
            self.refresh_buttons()
            self.draw()
            self.save()

    def clean_peer_notes(self, r, c, d):
        br, bc = r // 3 * 3, c // 3 * 3
        for i in range(9):
            self.notes[r][i].discard(d)
            self.notes[i][c].discard(d)
        for i in range(br, br + 3):
            for j in range(bc, bc + 3):
                self.notes[i][j].discard(d)

    def finish(self):
        self.won = True
        self.running = False
        self.cancel_tick()
        self.status(f"Решено за {self.fmt_time()}! Выберите уровень для новой игры.")
        self.refresh_buttons()
        self.draw()
        self.save()               # партия завершена: из файла она удаляется
        messagebox.showinfo("Судоку", f"Головоломка решена за {self.fmt_time()}!")

    # --- подсказки и проверка ---
    def show_candidates(self):
        if not self.sel or self.won:
            return
        r, c = self.sel
        if self.board[r][c] == 0:
            cand = candidates([row[:] for row in self.board], r, c)
            self.status("Возможные цифры: " + (", ".join(map(str, cand)) or "нет"))
        else:
            self.status("")

    def hint(self):
        if self.won or self.paused:
            return
        if self.hints_left <= 0:
            self.status("Подсказки закончились.")
            return
        wrong = lambda r, c: self.board[r][c] != self.solution[r][c]
        target = None
        if self.sel and self.editable(*self.sel) and wrong(*self.sel):
            target = self.sel
        else:
            options = [(r, c) for r in range(9) for c in range(9)
                       if self.editable(r, c) and wrong(r, c)]
            if options:
                target = random.choice(options)
        if target is None:
            return
        r, c = target
        self.board[r][c] = self.solution[r][c]
        self.notes[r][c].clear()
        self.clean_peer_notes(r, c, self.solution[r][c])
        self.hinted.add((r, c))
        self.sel = target
        self.hints_left -= 1
        self.show_errors = False
        self.status(f"Подсказка: строка {r + 1}, столбец {c + 1} — цифра "
                    f"{self.solution[r][c]}.")
        if self.board == self.solution:
            self.finish()
            return
        self.refresh_buttons()
        self.draw()
        self.save()

    def check(self):
        if self.won or self.paused:
            return
        self.show_errors = True
        wrong = sum(1 for r in range(9) for c in range(9)
                    if self.board[r][c] and self.board[r][c] != self.solution[r][c])
        self.status("Ошибок нет, всё верно." if wrong == 0
                    else f"Неверных цифр: {wrong} — они подсвечены красным.")
        self.draw()

    # --- отрисовка ---
    def has_conflict(self, r, c):
        v = self.board[r][c]
        if not v:
            return False
        for i in range(9):
            if i != c and self.board[r][i] == v:
                return True
            if i != r and self.board[i][c] == v:
                return True
        br, bc = r // 3 * 3, c // 3 * 3
        for i in range(br, br + 3):
            for j in range(bc, bc + 3):
                if (i, j) != (r, c) and self.board[i][j] == v:
                    return True
        return False

    def draw(self):
        cv, t = self.canvas, self.t
        cv.delete("all")
        round_rect(cv, M - 8, M - 8, M + SIZE + 8, M + SIZE + 8, 16,
                   fill=t["board"], outline=t["thick"], width=2)

        if self.paused:                      # цифры скрыты, чтобы нельзя было
            mid = M + SIZE / 2               # «подумать» во время паузы
            for i in range(0, 10, 3):
                p = M + i * CELL
                cv.create_line(p, M, p, M + SIZE, fill=t["line"], width=2)
                cv.create_line(M, p, M + SIZE, p, fill=t["line"], width=2)
            cv.create_text(mid, mid - 18, text="Пауза", fill=t["thick"],
                           font=self.f_pause)
            cv.create_text(mid, mid + 28, text="Нажмите «Продолжить» или пробел",
                           fill=t["muted"], font=self.f_small)
            return

        sel_val = self.board[self.sel[0]][self.sel[1]] if self.sel else 0
        for r in range(9):
            for c in range(9):
                x, y = M + c * CELL, M + r * CELL
                bad = (self.show_errors and self.board[r][c]
                       and self.board[r][c] != self.solution[r][c])
                color = None
                if bad:
                    color = t["err_bg"]
                elif self.sel:
                    sr, sc = self.sel
                    if (r, c) == self.sel:
                        color = t["sel"]
                    elif sel_val and self.board[r][c] == sel_val:
                        color = t["same"]
                    elif r == sr or c == sc or (r // 3, c // 3) == (sr // 3, sc // 3):
                        color = t["peer"]
                if color:
                    cv.create_rectangle(x, y, x + CELL, y + CELL, fill=color, outline="")

        for i in range(10):
            p = M + i * CELL
            if i % 3:
                cv.create_line(p, M, p, M + SIZE, fill=t["line"])
                cv.create_line(M, p, M + SIZE, p, fill=t["line"])
        for i in range(0, 10, 3):
            p = M + i * CELL
            cv.create_line(p, M, p, M + SIZE, fill=t["thick"], width=2)
            cv.create_line(M, p, M + SIZE, p, fill=t["thick"], width=2)

        if self.sel and not self.won:
            r, c = self.sel
            x, y = M + c * CELL, M + r * CELL
            cv.create_rectangle(x + 1, y + 1, x + CELL - 1, y + CELL - 1,
                                outline=t["accent"], width=3)

        for r in range(9):
            for c in range(9):
                x, y = M + c * CELL, M + r * CELL
                v = self.board[r][c]
                if v:
                    if self.puzzle[r][c]:
                        col, font = t["given"], self.f_given
                    elif (r, c) in self.hinted:
                        col, font = t["hint"], self.f_given
                    else:
                        col, font = t["user"], self.f_user
                    if self.has_conflict(r, c) or (
                            self.show_errors and v != self.solution[r][c]):
                        col = t["err"]
                    cv.create_text(x + CELL / 2, y + CELL / 2, text=str(v),
                                   fill=col, font=font)
                else:
                    for d in self.notes[r][c]:
                        nx = x + CELL * (1 / 6 + ((d - 1) % 3) / 3)
                        ny = y + CELL * (1 / 6 + ((d - 1) // 3) / 3)
                        cv.create_text(nx, ny, text=str(d), fill=t["note"],
                                       font=self.f_note)


if __name__ == "__main__":
    root = tk.Tk()
    SudokuApp(root)
    root.mainloop()
