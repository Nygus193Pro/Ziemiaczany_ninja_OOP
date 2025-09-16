# camera.py
# -------------------------------------------------------------------
# Manager obsługi kamery (OpenCV + Pygame):
# - otwieranie i zamykanie kamery,
# - pobieranie klatek (BGR -> RGB),
# - konwersja klatek do Surface Pygame,
# - zwracanie rozmiaru obrazu.
# -------------------------------------------------------------------

import cv2
import pygame as pg


class CameraManager:
    """Obsługuje kamerę – przechwytywanie obrazu i konwersję do Pygame."""

    def __init__(self, device_index: int = 0, flip: bool = True):
        self.device_index = device_index   # numer urządzenia (np. 0 = pierwsza kamera)
        self.flip = flip                   # czy odbijać obraz w poziomie
        self.cap = None                    # uchwyt do kamery (cv2.VideoCapture)
        self.size = None                   # rozdzielczość (szer., wys.)

    def open(self) -> None:
        """Otwiera kamerę przy użyciu OpenCV."""
        self.cap = cv2.VideoCapture(self.device_index)
        if not self.cap.isOpened():
            print("Nie udało się otworzyć kamery.")
            exit()

    def read_rgb(self):
        """Czyta jedną klatkę z kamery i zwraca w formacie RGB (numpy array)."""
        ret, frame_bgr = self.cap.read()
        if not ret:
            return None

        # Opcjonalne odbicie obrazu
        if self.flip:
            frame_bgr = cv2.flip(frame_bgr, 1)

        # Konwersja BGR -> RGB
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

        # Zapis rozmiaru przy pierwszym odczycie
        if self.size is None:
            h, w = frame_rgb.shape[:2]
            self.size = (w, h)

        return frame_rgb

    def to_surface(self, frame_rgb) -> pg.Surface:
        """Konwertuje ramkę RGB (numpy) na Surface Pygame do rysowania."""
        h, w = frame_rgb.shape[:2]
        surf = pg.image.frombuffer(frame_rgb.tobytes(), (w, h), "RGB").convert()
        return surf

    def get_size(self) -> tuple[int, int] | None:
        """Zwraca rozdzielczość obrazu (szer., wys.), jeśli znana."""
        return self.size

    def release(self) -> None:
        """Zamyka połączenie z kamerą i zwalnia zasoby."""
        if self.cap:
            self.cap.release()
            self.cap = None
