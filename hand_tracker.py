# hand_tracker.py
# -------------------------------------------------------------------
# Tracker dłoni z użyciem MediaPipe:
# - wykrywa dłoń/dłonie w obrazie,
# - zwraca współrzędne czubka palca wskazującego (landmark 8),
# - pozwala zamknąć zasoby po użyciu.
# -------------------------------------------------------------------

import mediapipe as mp


class HandTracker:
    """Obsługuje wykrywanie dłoni i pobieranie pozycji palca wskazującego."""

    def __init__(self, max_hands: int = 1, min_det: float = 0.6, min_track: float = 0.6) -> None:
        mp_hands = mp.solutions.hands
        # Inicjalizacja modelu MediaPipe Hands
        self._hands = mp_hands.Hands(
            static_image_mode=False,             # tryb wideo, nie pojedyncze obrazy
            max_num_hands=max_hands,             # ile dłoni maksymalnie wykrywać
            min_detection_confidence=min_det,    # próg pewności detekcji
            min_tracking_confidence=min_track,   # próg pewności śledzenia
        )

    def fingertip(self, frame_rgb, frame_size: tuple[int, int] | None):
        """Zwraca współrzędne (x, y) czubka palca wskazującego w pikselach."""
        if frame_rgb is None or frame_size is None:
            return None

        results = self._hands.process(frame_rgb)
        if not results.multi_hand_landmarks:
            return None

        # Bierzemy pierwszą wykrytą dłoń i landmark nr 8 (palec wskazujący)
        hand = results.multi_hand_landmarks[0]
        tip = hand.landmark[8]
        w, h = frame_size
        return int(tip.x * w), int(tip.y * h)

    def close(self) -> None:
        """Zamyka zasoby MediaPipe Hands."""
        self._hands.close()
