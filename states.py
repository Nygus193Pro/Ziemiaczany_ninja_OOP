# states.py
# -------------------------------------------------------------------
# Stany gry i prosty UI:
# - GameState: baza dla stanów (menu, wpisywanie imion, tabela, rozgrywka).
# - GameEngine: pętla gry, przełączanie stanów, globalne ustawienia.
# - Button: prosty przycisk UI (hover/klik).
# - MenuState: menu główne (start, poziom trudności, tryb 1/2 graczy, tabela).
# - NameInputState: ekran wpisywania imion graczy przed startem rozgrywki.
# - ScoreboardState: podgląd zapisanych wyników z pliku "scores.txt".
# Uwaga: logika rozgrywki jest w gameplay.py (PlayState).
# -------------------------------------------------------------------

from __future__ import annotations
import os
from typing import Optional, Callable
import pygame as pg
from gameplay import PlayState  # rozgrywka jest w gameplay.py

# ---------- kolory (schemat UI) ----------
BG = (18, 19, 22)
CARD = (45, 47, 54)
CARD_ACCENT = (66, 69, 78)
TXT = (235, 236, 240)
TXT_DIM = (200, 202, 206)
DANGER = (210, 70, 70)


# ===================== BAZA =====================

class GameState:
    """Interfejs bazowy dla stanów gry (menu, wpisywanie imion, tabela, gameplay)."""
    def on_enter(self, engine): pass      # wywoływane przy wejściu do stanu
    def on_exit(self, engine): pass       # wywoływane przy wyjściu ze stanu
    def handle(self, engine, events): pass# obsługa inputu/zdarzeń
    def update(self, engine, dt: float): pass   # logika i czas
    def render(self, engine): pass        # rysowanie na ekran


class GameEngine:
    """Pętla gry + ekran + globalne ustawienia i przełączanie stanów."""
    def __init__(self, screen: pg.Surface, audio=None, assets=None) -> None:
        self.screen = screen
        self.clock = pg.time.Clock()
        self.state: Optional[GameState] = None
        self.audio = audio
        self.assets = assets

        # globalne ustawienia gry
        self.difficulty: str = "Średni"
        self.player_count: int = 1  # 1 albo 2

        # pola używane w trybie 2 graczy
        self.player1_name: str = ""
        self.player2_name: str = ""
        self.current_player: int = 1
        self.p1_final_score: int = 0
        self.p2_final_score: int = 0

    def change_state(self, new_state: GameState) -> None:
        """Przełącza aktualny stan i woła lifecycle (on_exit/on_enter)."""
        if self.state:
            self.state.on_exit(self)
        self.state = new_state
        self.state.on_enter(self)

    def run(self, initial_state: GameState) -> None:
        """Główna pętla gry – eventy, update, render (60 FPS)."""
        self.change_state(initial_state)
        running = True
        while running:
            events = pg.event.get()
            for e in events:
                if e.type == pg.QUIT:
                    running = False
            dt = self.clock.tick(60) / 1000.0
            if self.state:
                self.state.handle(self, events)
                self.state.update(self, dt)
                self.state.render(self)
        pg.quit()


# ===================== UI: Button =====================

class Button:
    """Prosty przycisk UI: wykrywa hover/klik i rysuje etykietę."""
    def __init__(
        self,
        rect: pg.Rect,
        text: str,
        callback: Callable[[], None],
        *,
        font: Optional[pg.font.Font] = None,
        bg=(58, 60, 68),
        bg_hover=(72, 75, 84),
        fg=TXT,
        y_offset: int = -2,
    ) -> None:
        self.rect = rect
        self.text = text
        self.callback = callback
        self.font = font or pg.font.SysFont(None, 40, bold=True)
        self.bg = bg
        self.bg_hover = bg_hover
        self.fg = fg
        self.y_offset = y_offset
        self._hover = False

    def handle(self, events) -> None:
        """Aktualizuje stan hover i wywołuje callback po kliknięciu LPM."""
        mx, my = pg.mouse.get_pos()
        self._hover = self.rect.collidepoint(mx, my)
        for e in events:
            if e.type == pg.MOUSEBUTTONDOWN and e.button == 1 and self._hover:
                self.callback()

    def draw(self, surf: pg.Surface) -> None:
        """Rysuje prostokąt przycisku + tekst etykiety."""
        pg.draw.rect(surf, self.bg_hover if self._hover else self.bg, self.rect, border_radius=18)
        label = self.font.render(self.text, True, self.fg)
        lab_rect = label.get_rect(center=(self.rect.centerx, self.rect.centery + self.y_offset))
        surf.blit(label, lab_rect)


# ===================== MENU =====================

class MenuState(GameState):
    """Menu główne: przyciski Start/Poziom/Tryb/Tabela + przycisk zamknięcia."""
    def __init__(self) -> None:
        self.title_font = None
        self.subtitle_font = None
        self.btn_font = None
        self.panel_rect = pg.Rect(0, 0, 560, 420)
        self.buttons: list[Button] = []
        self.btn_close: Optional[Button] = None

    def _rebuild_ui(self, engine) -> None:
        """Przelicza i buduje UI zależnie od rozmiaru okna i ustawień gry."""
        w, h = engine.screen.get_size()

        gap = 22
        btn_h = 72
        num_btns = 4
        top_pad = 110
        bottom_pad = 50

        # szerokość panelu z limitem i marginesem
        panel_w = min(680, int(w * 0.9))
        # potrzebna wysokość pod przyciski/tytuły
        needed_h = top_pad + num_btns * btn_h + (num_btns - 1) * gap + bottom_pad
        # minimalna wysokość, ale nie większa niż okno-20
        base_h = max(520, needed_h)
        panel_h = min(base_h, h - 20)

        self.panel_rect.size = (panel_w, panel_h)
        self.panel_rect.center = (w // 2, h // 2)

        # --- budowa przycisków ---
        self.buttons.clear()
        btn_w = self.panel_rect.width - 80
        x = self.panel_rect.centerx - btn_w // 2
        y = self.panel_rect.top + top_pad  # start kolumny

        def add_button(label: str, cb):
            nonlocal y
            r = pg.Rect(x, y, btn_w, btn_h)
            y += btn_h + gap
            self.buttons.append(Button(r, label, cb, font=self.btn_font))

        # akcje przycisków
        def start():
            engine.change_state(NameInputState())  # zawsze pytamy o imię

        def cycle_diff():
            # obraca poziom trudności po liście
            order = ["Łatwy", "Średni", "Trudny", "Piekielny"]
            idx = order.index(engine.difficulty)
            engine.difficulty = order[(idx + 1) % len(order)]
            self._rebuild_ui(engine)

        def toggle_mode():
            # przełącznik 1 ↔ 2 graczy
            engine.player_count = 2 if engine.player_count == 1 else 1
            self._rebuild_ui(engine)

        def scoreboard():
            engine.change_state(ScoreboardState())

        add_button("Start", start)
        add_button(f"Poziom: {engine.difficulty}", cycle_diff)
        add_button(f"Tryb: {'1 gracz' if engine.player_count == 1 else '2 graczy'}", toggle_mode)
        add_button("Tabela wyników", scoreboard)

        # przycisk „x” w prawym górnym rogu panelu
        close_rect = pg.Rect(0, 0, 34, 34)
        close_rect.topright = (self.panel_rect.right - 14, self.panel_rect.top + 14)

        def do_quit():
            # sygnał do zamknięcia okna gry
            pg.event.post(pg.event.Event(pg.QUIT))

        self.btn_close = Button(
            close_rect, "x", do_quit,
            font=pg.font.SysFont(None, 28, bold=True),
            bg=(70, 72, 78), bg_hover=(210, 70, 70)
        )

    def on_enter(self, engine):
        """Inicjalizacja czcionek, start muzyki i budowa UI."""
        self.title_font = pg.font.SysFont(None, 64, bold=True)
        self.subtitle_font = pg.font.SysFont(None, 32)
        self.btn_font = pg.font.SysFont(None, 42, bold=True)
        if engine.audio:
            try:
                engine.audio.play_music("menu_sound", loop=True, volume=0.6)
            except FileNotFoundError as err:
                print("[audio]", err)
        self._rebuild_ui(engine)

    def on_exit(self, engine):
        """Wycisza muzykę menu przy przejściu do innego stanu."""
        if engine.audio:
            engine.audio.stop_music(fade_ms=300)

    def handle(self, engine, events):
        """Przekazuje zdarzenia do przycisków."""
        for b in self.buttons:
            b.handle(events)
        if self.btn_close:
            self.btn_close.handle(events)

    def update(self, engine, dt: float):
        """Menu nie ma logiki czasowej – zostawiamy puste."""
        pass

    def render(self, engine):
        """Rysuje panel, tytuły i przyciski menu."""
        screen = engine.screen
        screen.fill(BG)

        # panel
        pg.draw.rect(screen, CARD, self.panel_rect, border_radius=26)
        inner = self.panel_rect.inflate(-8, -8)
        pg.draw.rect(screen, CARD_ACCENT, inner, width=2, border_radius=24)

        # tytuły
        title = self.title_font.render("Ziemniaczany Ninja", True, TXT)
        sub = self.subtitle_font.render("Wybierz opcję poniżej", True, TXT_DIM)
        screen.blit(title, title.get_rect(midtop=(self.panel_rect.centerx, self.panel_rect.top + 20)))
        screen.blit(sub, sub.get_rect(midtop=(self.panel_rect.centerx, self.panel_rect.top + 76)))

        # przyciski
        for b in self.buttons:
            b.draw(screen)
        if self.btn_close:
            self.btn_close.draw(screen)

        pg.display.flip()


# ===================== WPISYWANIE IMION =====================

class NameInputState(GameState):
    """Ekran pobierania imion graczy (1 lub 2) przed startem rozgrywki."""
    def __init__(self) -> None:
        self.font = None
        self.input_font = None
        self.input_text = ""
        self.current_input = 1
        self.box = pg.Rect(0, 0, 420, 58)

    def on_enter(self, engine):
        """Reset czcionek i pól, wyczyszczenie imion w engine."""
        self.font = pg.font.SysFont(None, 42, bold=True)
        self.input_font = pg.font.SysFont(None, 40)
        self.input_text = ""
        self.current_input = 1
        engine.player1_name = ""
        engine.player2_name = ""

    def handle(self, engine, events):
        """Obsługa wpisywania, zatwierdzania i cofania."""
        for e in events:
            if e.type == pg.KEYDOWN:
                if e.key in (pg.K_RETURN, pg.K_KP_ENTER):
                    # zatwierdź aktualne imię; dla 2 graczy przejdź do drugiego
                    name = (self.input_text.strip() or f"Gracz {self.current_input}")
                    if self.current_input == 1:
                        engine.player1_name = name
                        if engine.player_count == 2:
                            self.current_input = 2
                            self.input_text = ""
                        else:
                            engine.change_state(PlayState())
                    else:
                        engine.player2_name = name
                        engine.change_state(PlayState())
                elif e.key == pg.K_BACKSPACE:
                    self.input_text = self.input_text[:-1]
                elif e.key == pg.K_ESCAPE:
                    engine.change_state(MenuState())
                else:
                    # dopisywanie znaków drukowalnych (limit 16)
                    if e.unicode and e.unicode.isprintable() and len(self.input_text) < 16:
                        self.input_text += e.unicode

    def render(self, engine):
        """Rysuje prompt, pole tekstowe i podpowiedzi klawiszy."""
        screen = engine.screen
        screen.fill(BG)
        ask = "Podaj imię Gracza 1:" if self.current_input == 1 else "Podaj imię Gracza 2:"
        t = self.font.render(ask, True, TXT)
        screen.blit(t, t.get_rect(center=(screen.get_width() // 2, 120)))

        self.box.center = (screen.get_width() // 2, 200)
        pg.draw.rect(screen, CARD, self.box, border_radius=12)
        pg.draw.rect(screen, CARD_ACCENT, self.box, width=2, border_radius=12)

        txt = self.input_font.render(self.input_text, True, TXT)
        screen.blit(txt, (self.box.x + 12, self.box.y + 12))

        hint = pg.font.SysFont(None, 28).render("ENTER — zatwierdź,  BACKSPACE — usuń,  ESC — wstecz", True, TXT_DIM)
        screen.blit(hint, hint.get_rect(center=(screen.get_width() // 2, 270)))
        pg.display.flip()


# ===================== TABELA WYNIKÓW =====================

class ScoreboardState(GameState):
    """Podgląd wyników z pliku 'scores.txt' (ostatnie 12 wpisów)."""
    def __init__(self) -> None:
        self.lines: list[str] = []

    def on_enter(self, engine):
        """Wczytuje linie z pliku jeśli istnieje; przycina do 12 ostatnich."""
        self.lines = []
        if os.path.exists("scores.txt"):
            with open("scores.txt", "r", encoding="utf-8") as f:
                self.lines = [ln.strip() for ln in f.readlines()][-12:]

    def handle(self, engine, events):
        """Wyjście z tabeli klawiszami ENTER/ESC/BACKSPACE do Menu."""
        for e in events:
            if e.type == pg.KEYDOWN and e.key in (pg.K_ESCAPE, pg.K_RETURN, pg.K_BACKSPACE):
                engine.change_state(MenuState())

    def render(self, engine):
        """Rysuje tytuł, listę wyników i podpowiedź sterowania."""
        screen = engine.screen
        screen.fill(BG)
        title = pg.font.SysFont(None, 56, bold=True).render("Tabela wyników", True, TXT)
        screen.blit(title, title.get_rect(center=(screen.get_width() // 2, 70)))

        font = pg.font.SysFont(None, 34)
        y = 120
        for ln in reversed(self.lines):
            t = font.render(ln, True, TXT)
            screen.blit(t, (60, y))
            y += 38

        hint = pg.font.SysFont(None, 28).render("ENTER/ESC — wstecz", True, TXT_DIM)
        screen.blit(hint, hint.get_rect(center=(screen.get_width() // 2, screen.get_height() - 40)))
        pg.display.flip()
