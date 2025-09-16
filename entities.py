# potato.py
# -------------------------------------------------------------------
# Moduł obiektów „ziemniaczanych” dla gry:
# - Potato: pojedynczy ziemniak spadający z góry (różne typy).
# - SliceEffect: krótki efekt po przecięciu (fade + lekkie powiększenie/obrót).
# - PotatoSpawner: generator nowych ziemniaków, steruje czasem i losowaniem.
# -------------------------------------------------------------------

from __future__ import annotations
import random
import pygame as pg


class Potato:
    """Reprezentuje pojedynczego ziemniaka na ekranie (pozycja, obrót, rysowanie)."""

    def __init__(
        self,
        kind: str,               # "good" | "bad" | "gold" | "green" | "red"
        x: float,
        y: float,
        fall_speed: float,       # px/s
        spin: float = 120.0,     # stopnie/sek (może być ujemne)
        img: pg.Surface | None = None,
    ) -> None:
        # Stan i parametry ruchu/obrotu
        self.kind = kind
        self.x = float(x)
        self.y = float(y)
        self.vy = float(fall_speed)
        self.spin = float(spin)
        self.angle = 0.0

        # Domyślny placeholder, jeśli nie podano gotowego obrazka
        if img is None:
            size = 80
            img = pg.Surface((size, size), pg.SRCALPHA)
            color_map = {
                "good": (200, 170, 90),
                "bad":  (170, 60, 60),
                "gold": (230, 200, 40),
                "green":(70, 200, 90),
                "red":  (220, 70, 70),
            }
            color = color_map.get(kind, (200, 170, 90))
            pg.draw.circle(img, color, (size // 2, size // 2), size // 2)

        self.img: pg.Surface = img

    def update(self, dt: float) -> None:
        """Integruje ruch w dół i inkrementuje kąt obrotu."""
        self.y += self.vy * dt
        self.angle = (self.angle + self.spin * dt) % 360

    def rect(self) -> pg.Rect:
        """Prostokąt oparty o środek — używane do kolizji/hit-testów."""
        return self.img.get_rect(center=(int(self.x), int(self.y)))

    def draw(self, screen: pg.Surface) -> None:
        """Rysuje ziemniaka (z obrotem, jeśli kąt != 0)."""
        if self.angle:
            rotated = pg.transform.rotate(self.img, self.angle)
            r = rotated.get_rect(center=(int(self.x), int(self.y)))
            screen.blit(rotated, r.topleft)
        else:
            r = self.img.get_rect(center=(int(self.x), int(self.y)))
            screen.blit(self.img, r.topleft)


class SliceEffect:
    """Krótki efekt wizualny po przecięciu: fade-out + delikatna zmiana skali/rotacji."""

    def __init__(self, img: pg.Surface, x: float, y: float) -> None:
        self.base_img = img
        self.x = float(x)
        self.y = float(y)
        self.life = 0.0           # czas trwania od startu
        self.max_life = 0.35      # całkowity czas efektu (s)
        self.rot = random.uniform(-20, 20)  # lekka losowa rotacja

    @property
    def alive(self) -> bool:
        """Czy efekt jeszcze trwa — do czyszczenia listy efektów."""
        return self.life < self.max_life

    def update(self, dt: float) -> None:
        """Zwiększa licznik życia efektu."""
        self.life += dt

    def draw(self, screen: pg.Surface) -> None:
        """Rysuje efekt: wraz z czasem rośnie skala i spada alfa."""
        t = max(0.0, min(1.0, self.life / self.max_life))
        scale = 0.9 + 0.25 * t       # skala 0.9 -> 1.15
        alpha = int(230 * (1.0 - t)) # alfa 230 -> 0

        img = self.base_img
        if scale != 1.0:
            w, h = img.get_size()
            img = pg.transform.smoothscale(img, (int(w * scale), int(h * scale)))
        if self.rot:
            img = pg.transform.rotate(img, self.rot)

        # Upewniamy się, że możemy bezpiecznie ustawić alfę
        if img.get_flags() & pg.SRCALPHA:
            img = img.copy()
        img.set_alpha(alpha)

        r = img.get_rect(center=(int(self.x), int(self.y)))
        screen.blit(img, r.topleft)


class PotatoSpawner:
    """Losuje tworzenie nowych ziemniaków w czasie — osobne timery dla 'good' i 'bad'."""

    def __init__(
        self,
        screen_w: int,
        delay_ms_good: int = 1500,  # co ile minimalnie spawn „good/specjalnych”
        delay_ms_bad: int = 2500,   # co ile minimalnie spawn „bad”
        max_on_screen: int = 5,     # limit jednoczesnych ziemniaków
    ) -> None:
        self.screen_w = screen_w
        self.delay_good = int(delay_ms_good)
        self.delay_bad = int(delay_ms_bad)
        self.max_on_screen = int(max_on_screen)
        self.timer_good = 0
        self.timer_bad = 0

    def reset(self) -> None:
        """Czyści timery — wywoływane przy starcie/ponownym uruchomieniu gry."""
        self.timer_good = 0
        self.timer_bad = 0

    def try_spawn(
        self,
        dt_ms: int,
        potatoes: list[Potato],
        *,
        fall_speed: float,
        good_img: pg.Surface,
        bad_img: pg.Surface,
        specials: dict[str, tuple[pg.Surface, float]] | None = None,  # {nazwa: (img, prawdopodobieństwo)}
    ) -> None:

        """Próbuje dodać nowego ziemniaka zgodnie z timerami i limitami."""
        # Aktualizacja liczników czasu (w ms)
        self.timer_good += int(dt_ms)
        self.timer_bad += int(dt_ms)

        # Jeśli pełno na ekranie — nic nie rób
        if len(potatoes) >= self.max_on_screen:
            return

        # Kanał „good” + ewentualne specjalne
        if self.timer_good >= self.delay_good:
            margin = max(10, good_img.get_width() // 2)
            x = random.randint(margin, max(margin, self.screen_w - margin))
            y = -margin
            spd = float(fall_speed) * random.uniform(0.9, 1.3)
            spin = random.uniform(60, 180) * random.choice((-1, 1))

            kind = "good"
            img_to_use = good_img

            # Losowanie specjalnych na podstawie skumulowanego prawdopodobieństwa
            if specials:
                r = random.random()
                acc = 0.0
                for k, (img_k, p) in specials.items():
                    acc += max(0.0, float(p))
                    if r < acc:
                        kind = k
                        img_to_use = img_k
                        break

            potatoes.append(Potato(kind, x, y, spd, spin=spin, img=img_to_use))
            self.timer_good = 0

        # Sprawdź limit ponownie, zanim dodasz „bad”
        if len(potatoes) >= self.max_on_screen:
            return

        # Kanał „bad”
        if self.timer_bad >= self.delay_bad:
            margin = max(10, bad_img.get_width() // 2)
            x = random.randint(margin, max(margin, self.screen_w - margin))
            y = -margin
            spd = float(fall_speed) * random.uniform(0.9, 1.3)
            spin = random.uniform(60, 180) * random.choice((-1, 1))
            potatoes.append(Potato("bad", x, y, spd, spin=spin, img=bad_img))
            self.timer_bad = 0
