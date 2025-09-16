# main.py
# -------------------------------------------------------------------
# Punkt startowy gry:
# - inicjalizuje Pygame i kamerę,
# - ustawia okno gry na rozmiar kamery,
# - tworzy managery (audio, assety, engine),
# - uruchamia pierwszy stan (menu).
# -------------------------------------------------------------------

import pygame as pg
from states import GameEngine, MenuState
from audio import AudioManager
from assets_manager import AssetManager
from camera import CameraManager


def main() -> None:
    """Funkcja startowa – przygotowuje kamerę, okno gry i uruchamia engine."""

    pg.init()
    cam_w, cam_h = 1280, 720  # domyślny rozmiar okna, jeśli kamera nie zwróci wymiarów

    # --- 1) Próba odczytania rozmiaru z kamery ---
    try:
        probe = CameraManager(device_index=0, flip=True)
        probe.open()
        _ = probe.read_rgb()
        size = probe.get_size()
        if size:
            cam_w, cam_h = size
            print(f"[main] kamera rozmiar: {cam_w}x{cam_h}")
        else:
            print("[main] kamera nie zwróciła rozmiaru, używam 1280x720")
    except Exception as e:
        print("[main] nie udało się odczytać kamery:", e)
    finally:
        try:
            probe.release()
        except Exception:
            pass

    # --- 2) Ustaw okno gry dokładnie na rozmiar kamery ---
    screen = pg.display.set_mode((cam_w, cam_h))
    pg.display.set_caption("Ziemniaczany Ninja (OOP)")

    # --- 3) Utworzenie managerów i start pętli gry ---
    audio = AudioManager(base_dir="assets/sounds")       # dźwięki
    assets = AssetManager(base_dir="assets/images")      # grafiki
    engine = GameEngine(screen, audio=audio, assets=assets)  # silnik gry
    engine.run(MenuState())  # start od menu


if __name__ == "__main__":
    main()  # uruchomienie gry, gdy plik jest odpalony bezpośrednio
