from __future__ import annotations
from typing import Optional
import pygame as pg
from camera import CameraManager
from hand_tracker import HandTracker
from entities import Potato, PotatoSpawner

# Profil trudności → parametry spawnu i bonusów
PROFILES = {
    "Łatwy":     dict(fall_min=220, fall_max=320, good_min=900,  bad_min=1400,
                      specials={"gold": 0.1, "green": 0.1, "red": 0.05}),
    "Średni":    dict(fall_min=300, fall_max=420, good_min=700,  bad_min=1100,
                      specials={"gold": 0.9, "green": 0.08, "red": 0.06}),
    "Trudny":    dict(fall_min=360, fall_max=520, good_min=600,  bad_min=1000,
                      specials={"gold": 0.08, "green": 0.07, "red": 0.07}),
    "Piekielny": dict(fall_min=420, fall_max=620, good_min=500,  bad_min=900,
                      specials={"gold": 0.07, "green": 0.05, "red": 0.1}),
}

class SlicePiece:
    """Połówka po rozcięciu: prosty 'rigid body' 2D z rotacją i życiem (life)."""
    def __init__(self, surf: pg.Surface, x: float, y: float, vx: float, vy: float, spin: float) -> None:
        self.surf = surf            # tekstura połówki
        self.x = x                  # pozycja środka X
        self.y = y                  # pozycja środka Y
        self.vx = vx                # prędkość pozioma
        self.vy = vy                # prędkość pionowa (ujemna = do góry na starcie)
        self.spin = spin            # prędkość kątowa (deg/s)
        self.angle = 0.0            # aktualny kąt do rysowania
        self.life = 0.0             # czas życia (sekundy), używany do auto-sprzątania

    def update(self, dt: float) -> None:
        """Integracja pozycji, prosty 'gravity' i narastanie kąta."""
        self.life += dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 1200 * dt        # grawitacja (piksele/s^2) – szybkie opadanie
        self.angle = (self.angle + self.spin * dt) % 360

    def draw(self, screen: pg.Surface) -> None:
        """Rysuje obracającą się połówkę wokół jej środka."""
        img = pg.transform.rotozoom(self.surf, self.angle, 1.0)
        rect = img.get_rect(center=(int(self.x), int(self.y)))
        screen.blit(img, rect.topleft)


class PlayState:
    """Stan rozgrywki. Zarządza wejściem (kamera+tracker), spawnerem, fizyką, kolizją, HUD i flow gry."""
    def __init__(self) -> None:
        # --- HUD / miecz
        self.score_icon: Optional[pg.Surface] = None
        self.heart_icon: Optional[pg.Surface] = None
        self.sword_img: Optional[pg.Surface] = None

        # --- sprite'y ziemniaków wg rodzaju
        self.good_img: Optional[pg.Surface] = None
        self.bad_img: Optional[pg.Surface] = None
        self.gold_img: Optional[pg.Surface] = None
        self.green_img: Optional[pg.Surface] = None
        self.red_img: Optional[pg.Surface] = None

        # --- połówki do animacji cięcia oraz ich aktywne „cząstki”
        self.halves: dict[str, tuple[pg.Surface, pg.Surface]] = {}
        self.slices: list[SlicePiece] = []

        # --- wejścia (kamera, śledzenie dłoni) + ostatnia klatka jako Surface
        self.camera: Optional[CameraManager] = None
        self.tracker: Optional[HandTracker] = None
        self.finger_pos: Optional[tuple[int, int]] = None
        self.cam_surf: Optional[pg.Surface] = None

        # --- gameplay: lista obiektów, spawner, prędkość opadania, flagi stanu
        self.potatoes: list[Potato] = []
        self.spawner: Optional[PotatoSpawner] = None
        self.fall_speed: float = 320.0
        self.game_over: bool = False
        self.paused: bool = False

        # --- profil trudności + „ramping” (co 10 pkt)
        self.diff_profile: dict = {}
        self._next_ramp_at = 10

        # --- wynik/życia
        self.score: int = 0
        self.lives: int = 3
        self.max_lives: int = 5

    # ===== helpers =====
    def _hit_potato(self, p: Potato) -> bool:
        """Kolizja koło–koło (miecz ~kółko o promieniu sword_r vs ziemniak ~kółko od sprite'a)."""
        if not self.finger_pos:
            return False
        fx, fy = self.finger_pos
        px, py = float(p.x), float(p.y)

        sword_r = 18  # promień „miecza” (wystarczy mały dla responsywności)
        # przybliżamy promień ziemniaka jako 30% min(w,h) sprite'a
        pr = min(p.img.get_width(), p.img.get_height()) * 0.30

        dx = fx - px
        dy = fy - py
        # unikamy sqrt: porównujemy kwadraty odległości i sumy promieni
        return (dx * dx + dy * dy) <= (sword_r + pr) * (sword_r + pr)

    def _maybe_ramp(self):
        """Co 10 punktów: zwiększ prędkość spadania i skracaj odstępy spawnów aż do limitów profilu."""
        if not self.diff_profile or not self.spawner:
            return

        while self.score >= self._next_ramp_at:
            # prędkość opadania rośnie, ale nigdy ponad fall_max
            self.fall_speed = min(self.fall_speed + 20, self.diff_profile["fall_max"])
            # czasy pomiędzy spawnami skracamy, ale nie schodzimy poniżej good_min/bad_min
            self.spawner.delay_good = max(self.diff_profile["good_min"], self.spawner.delay_good - 80)
            self.spawner.delay_bad  = max(self.diff_profile["bad_min"],  self.spawner.delay_bad  - 80)
            self._next_ramp_at += 10

    def _split_sheet(self, sheet: pg.Surface, target_w: int, target_h: int) -> tuple[pg.Surface, pg.Surface]:
        """Dzieli poziomy arkusz 'połówek' na lewą i prawą – po wcześniejszym dopasowaniu rozmiaru."""
        scaled = pg.transform.smoothscale(sheet, (target_w, target_h))
        w, h = scaled.get_size()
        left = scaled.subsurface((0, 0, w // 2, h)).copy()
        right = scaled.subsurface((w // 2, 0, w - w // 2, h)).copy()
        return left, right

    def _spawn_slices(self, kind: str, x: float, y: float):
        """Tworzy dwa 'SlicePiece' z gotowych połówek dla danego typu ziemniaka."""
        halves = self.halves.get(kind)
        if not halves:
            return
        left_s, right_s = halves
        # startowe prędkości: lekki rozrzut poziomy i wyrzut w górę
        self.slices.append(SlicePiece(left_s,  x - 4, y, -180, -220, -260))
        self.slices.append(SlicePiece(right_s, x + 4, y,  180, -220,  260))

    # ===== lifecycle =====
    def on_enter(self, engine):
        """Inicjalizacja stanu rozgrywki po wejściu: audio, profil, spawner, kamera, assety, tracker."""
        # --- muzyka tła (bez twardego crasha, jeśli brak plików)
        if engine.audio:
            try:
                engine.audio.play_music("game_music", loop=True, volume=0.4)
            except FileNotFoundError as err:
                print("[audio]", err)

        # --- profil trudności i wstępne parametry
        diff_name = getattr(engine, "difficulty", "Średni")
        self.diff_profile = PROFILES.get(diff_name, PROFILES["Średni"])
        self.fall_speed = float(self.diff_profile["fall_min"])
        self._next_ramp_at = 10

        # --- spawner (timery w milisekundach)
        sw, _ = engine.screen.get_size()
        self.spawner = PotatoSpawner(
            screen_w=sw,
            delay_ms_good=max(self.diff_profile["good_min"], 1000),
            delay_ms_bad=max(self.diff_profile["bad_min"], 1800),
            max_on_screen=5,
        )
        self.spawner.reset()

        # --- kamera (otwórz, jeśli dostępna)
        self.camera = CameraManager(device_index=0, flip=True)
        try:
            self.camera.open()
        except Exception as e:
            print("[camera] Nie udało się otworzyć kamery:", e)
            self.camera = None

        # --- assety (sprite'y HUD i ziemniaków + arkusze połówek)
        if engine.assets:
            try:
                self.score_icon = engine.assets.image("potato.png", size=(40, 40))
                self.heart_icon = engine.assets.image("heart_.png", size=(40, 40))
                self.sword_img  = engine.assets.image("sword.png",   size=(120, 120))

                self.good_img  = engine.assets.image("potato.png",       size=(100, 100))
                self.bad_img   = engine.assets.image("bad_potato3.png",  size=(100, 100))
                self.gold_img  = engine.assets.image("gold_potato.png",  size=(100, 100))
                self.green_img = engine.assets.image("green_potato.png", size=(100, 100))
                self.red_img   = engine.assets.image("red_potato.png",   size=(110, 100))

                # --- Budowa mapy 'połówek' dla animacji cięcia (wykorzystuje split_sheet)
                self.halves.clear()
                # good
                sheet = engine.assets.image("half_good_potato.png", size=(self.good_img.get_width(), self.good_img.get_height()))
                self.halves["good"] = self._split_sheet(sheet, self.good_img.get_width(), self.good_img.get_height())
                # bad
                sheet = engine.assets.image("bad_half_potato.png", size=(self.bad_img.get_width(), self.bad_img.get_height()))
                self.halves["bad"] = self._split_sheet(sheet, self.bad_img.get_width(), self.bad_img.get_height())
                # gold
                sheet = engine.assets.image("half_gold_potato.png", size=(self.gold_img.get_width(), self.gold_img.get_height()))
                self.halves["gold"] = self._split_sheet(sheet, self.gold_img.get_width(), self.gold_img.get_height())
                # green
                sheet = engine.assets.image("half_green_potato.png", size=(self.green_img.get_width(), self.green_img.get_height()))
                self.halves["green"] = self._split_sheet(sheet, self.green_img.get_width(), self.green_img.get_height())
                # red
                sheet = engine.assets.image("half_red_potato.png", size=(self.red_img.get_width(), self.red_img.get_height()))
                self.halves["red"] = self._split_sheet(sheet, self.red_img.get_width(), self.red_img.get_height())
            except FileNotFoundError as err:
                print("[assets]", err)

        # --- reset stanu rundy
        self.potatoes.clear()
        self.slices.clear()
        self.score = 0
        self.lives = 3
        self.game_over = False
        self.paused = False
        self.cam_surf = None

        # --- tracker dłoni (MediaPipe wrapper)
        self.tracker = HandTracker(max_hands=1, min_det=0.6, min_track=0.6)

    def on_exit(self, engine):
        """Sprzątanie po wyjściu ze stanu."""
        if engine.audio:
            engine.audio.stop_music(fade_ms=300)
        if self.camera:
            self.camera.release()
            self.camera = None
        if self.tracker:
            self.tracker.close()
            self.tracker = None

    # ===== main loop =====
    def handle(self, engine, events):
        """Obsługa klawiatury: ESC → Menu, P → pauza (o ile nie game over)."""
        for e in events:
            if e.type == pg.KEYDOWN:
                if e.key == pg.K_ESCAPE:
                    # dynamiczny import, aby uniknąć cykli importów między states.py
                    MenuState = __import__('states').MenuState
                    engine.change_state(MenuState())
                elif e.key == pg.K_p and not self.game_over:
                    self.paused = not self.paused

    def update(self, engine, dt: float):
        """Aktualizacja stanu co klatkę: kamera/hand, spawn, ruch, kolizje, czyszczenie, ramping, game-over."""
        if self.game_over or self.paused:
            return

        # 1) WEJŚCIE: odczyt ramki kamery i wyznaczenie pozycji palca (finger_pos)
        frame = None
        if self.camera:
            frame = self.camera.read_rgb()
            if frame is not None:
                self.cam_surf = self.camera.to_surface(frame)
                if self.tracker and self.camera:
                    # zwraca (x,y) w przestrzeni ekranu dopasowanej do Surface
                    self.finger_pos = self.tracker.fingertip(frame, self.camera.get_size())
            else:
                self.finger_pos = None
                self.cam_surf = None

        # 2) SPAWN: próbujemy zespawnować nowe ziemniaki wg timerów i prawdopodobieństw 'specials'
        if self.spawner and self.good_img and self.bad_img:
            specials = {
                "gold":  (self.gold_img,  self.diff_profile["specials"]["gold"]),
                "green": (self.green_img, self.diff_profile["specials"]["green"]),
                "red":   (self.red_img,   self.diff_profile["specials"]["red"]),
            }
            self.spawner.try_spawn(
                int(dt * 1000),           # dt w ms dla liczników wewnątrz spawnera
                self.potatoes,            # lista jest wypełniana nowymi obiektami
                fall_speed=self.fall_speed,
                good_img=self.good_img,
                bad_img=self.bad_img,
                specials=specials,
            )

        # 3) RUCH: zaktualizuj wszystkie obiekty (ziemniaki + połówki)
        for p in self.potatoes:
            p.update(dt)
        for s in self.slices:
            s.update(dt)

        # 4) KOLIZJE: używa finger_pos z TEJ SAMEJ klatki kamery (spójność wejście→reakcja)
        if self.finger_pos:
            for p in self.potatoes[:]:  # kopiujemy, bo usuwamy elementy
                if self._hit_potato(p):
                    # animacja rozcięcia (dodaje dwa SlicePiece)
                    self._spawn_slices(p.kind, p.x, p.y)

                    # efekty punktowe/życia zależnie od rodzaju
                    if p.kind == "good":
                        self.score += 1
                        if engine.audio:
                            try:
                                engine.audio.sfx("good_potato_sound", volume=0.9)
                            except FileNotFoundError:
                                pass
                    elif p.kind == "bad":
                        self.lives -= 1
                        if engine.audio:
                            try:
                                engine.audio.sfx("bad_potato_sound", volume=1.0)
                            except FileNotFoundError:
                                pass
                    elif p.kind == "gold":
                        self.score += 5
                        if engine.audio:
                            try:
                                engine.audio.sfx("gold_potato_sound", volume=0.9)
                            except FileNotFoundError:
                                pass
                    elif p.kind == "green":
                        self.lives = min(self.max_lives, self.lives + 1)
                        if engine.audio:
                            try:
                                engine.audio.sfx("green_potato_sound", volume=0.9)
                            except FileNotFoundError:
                                pass
                    elif p.kind == "red":
                        self.lives = 0
                        if engine.audio:
                            try:
                                engine.audio.sfx("red_potato_sound", volume=1.0)
                            except FileNotFoundError:
                                pass

                    # usuwamy trafiony obiekt z gry
                    self.potatoes.remove(p)

        # 5) SPRZĄTANIE: usuń obiekty poza ekranem i stare połówki
        sh = engine.screen.get_height()
        self.potatoes = [p for p in self.potatoes if p.y < sh]                       # ziemniaki, które wypadły – znikają
        self.slices   = [s for s in self.slices if s.y < sh + 120 and s.life < 1.2]  # połówki żyją krótko i mogą spaść niżej

        # 6) RAMPING + GAME OVER: zwiększ trudność i obsłuż koniec gry
        self._maybe_ramp()
        if self.lives <= 0:
            self._finish_round(engine)

    def _finish_round(self, engine):
        """Koniec rundy: prosta plansza 'Game Over', zapis wyniku i flow dla 1/2 graczy."""
        self.game_over = True

        # --- krótkie wyświetlenie wyniku na tle ostatniej klatki
        self.render(engine)
        big = pg.font.SysFont(None, 64)
        small = pg.font.SysFont(None, 36)
        t1 = big.render("GAME OVER", True, (255, 80, 80))
        t2 = small.render(f"Wynik: {self.score}", True, (255, 255, 255))
        engine.screen.blit(t1, t1.get_rect(center=(engine.screen.get_width() // 2, engine.screen.get_height() // 2 - 20)))
        engine.screen.blit(t2, t2.get_rect(center=(engine.screen.get_width() // 2, engine.screen.get_height() // 2 + 30)))
        pg.display.flip()
        pg.time.delay(1500)

        # --- zapis i przełączanie graczy (2P) albo powrót do menu (Solo)
        if getattr(engine, "player_count", 1) == 2:
            if engine.current_player == 1:
                # zachowaj wynik P1 i przełącz na P2
                engine.p1_final_score = self.score
                engine.current_player = 2
                engine.screen.fill((0, 0, 0))
                msg = pg.font.SysFont(None, 48).render("Gracz numer 2", True, (255, 255, 255))
                engine.screen.blit(msg, msg.get_rect(center=(engine.screen.get_width() // 2, engine.screen.get_height() // 2)))
                pg.display.flip()
                pg.time.delay(1200)
                engine.change_state(PlayState())
            else:
                # zakończ 2P: zapisz oba wyniki i wróć do menu
                engine.p2_final_score = self.score
                total = engine.p1_final_score + engine.p2_final_score
                n1 = engine.player1_name or "Gracz 1"
                n2 = engine.player2_name or "Gracz 2"
                try:
                    with open("scores.txt", "a", encoding="utf-8") as f:
                        f.write(f"{n1} & {n2}: Gracz 1={engine.p1_final_score}, Gracz 2={engine.p2_final_score}, Total={total}\n")
                except Exception as ex:
                    print("[scores] zapis nieudany:", ex)

                # reset i powrót do menu
                engine.current_player = 1
                engine.p1_final_score = 0
                engine.p2_final_score = 0
                MenuState = __import__('states').MenuState
                engine.change_state(MenuState())
        else:
            # Solo: zapis wyniku i powrót do menu
            n1 = engine.player1_name or "Gracz 1"
            try:
                with open("scores.txt", "a", encoding="utf-8") as f:
                    f.write(f"{n1} (Solo): {self.score}\n")
            except Exception as ex:
                print("[scores] zapis nieudany:", ex)
            MenuState = __import__('states').MenuState
            engine.change_state(MenuState())

    def render(self, engine):
        """Rysowanie: tło z kamery, obiekty i HUD + nakładka pauzy."""
        # --- tło: ostatnia klatka z update(); fallback: ciemnoszare tło
        if self.cam_surf is not None:
            engine.screen.blit(self.cam_surf, (0, 0))
        else:
            engine.screen.fill((20, 20, 20))

        # --- aktywne ziemniaki i połówki
        for p in self.potatoes:
            p.draw(engine.screen)
        for s in self.slices:
            s.draw(engine.screen)

        # --- miecz (sprite miecza renderowany na pozycji palca)
        if self.sword_img and self.finger_pos:
            engine.screen.blit(self.sword_img, self.sword_img.get_rect(center=self.finger_pos))

        # --- HUD: wynik + serca
        font = pg.font.SysFont(None, 36)
        if self.score_icon:
            engine.screen.blit(self.score_icon, (7, 7))
        engine.screen.blit(font.render(str(self.score), True, (255, 255, 255)), (60, 18))

        if self.heart_icon:
            for i in range(self.lives):
                engine.screen.blit(self.heart_icon, (i * 45, 50))

        # --- pauza: półprzezroczysta nakładka i napis
        if self.paused and not self.game_over:
            overlay = pg.Surface(engine.screen.get_size(), pg.SRCALPHA)
            overlay.fill((0, 0, 0, 140))
            engine.screen.blit(overlay, (0, 0))
            t = pg.font.SysFont(None, 64).render("PAUZA", True, (255, 255, 255))
            engine.screen.blit(t, t.get_rect(center=(engine.screen.get_width() // 2, engine.screen.get_height() // 2)))

        pg.display.flip()
