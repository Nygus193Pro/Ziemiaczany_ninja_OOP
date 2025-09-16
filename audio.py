# audio.py
# -------------------------------------------------------------------
# AudioManager – prosta warstwa audio dla gry:
# - rozwiązuje ścieżki do plików dźwiękowych,
# - odtwarza muzykę w tle (pg.mixer.music),
# - odtwarza efekty (SFX) z cache'owaniem Sound,
# - kontroluje głośność, pauzę, wznawianie i zatrzymanie.
# Obsługiwane rozszerzenia: .wav / .mp3 / .ogg
# -------------------------------------------------------------------

import os
import pygame as pg
from typing import Optional, Dict


class AudioManager:
    """Zarządza muzyką i efektami dźwiękowymi (mixer + cache Sound)."""

    def __init__(self, base_dir: str = "assets/sounds", channels: int = 8) -> None:
        self.base_dir = base_dir
        # Inicjalizacja mikséra Pygame tylko raz + ustawienie liczby kanałów
        if not pg.mixer.get_init():
            pg.mixer.init()
        pg.mixer.set_num_channels(channels)
        self._sound_cache: Dict[str, pg.mixer.Sound] = {}  # pamięć podręczna SFX

    def _resolve(self, name: str) -> Optional[str]:
        """Zwraca pełną ścieżkę do pliku audio; dopina rozszerzenia gdy brak."""
        base, ext = os.path.splitext(name)
        candidates = []
        if ext:
            p = name if os.path.isabs(name) else os.path.join(self.base_dir, name)
            candidates.append(p)
        else:
            for e in (".wav", ".mp3", ".ogg"):
                candidates.append(os.path.join(self.base_dir, name + e))
        for p in candidates:
            if os.path.exists(p):
                return p
        return None

    def play_music(self, name: str, *, loop: bool = True, volume: float = 0.6) -> None:
        """Ładuje i gra muzykę w tle; pętla jeśli loop=True; ustawia głośność."""
        path = self._resolve(name)
        if path is None:
            raise FileNotFoundError(
                f"Nie znaleziono muzyki: {name} (.wav/.mp3/.ogg) w {self.base_dir}"
            )
        try:
            pg.mixer.music.stop()  # zatrzymaj poprzedni utwór, jeśli gra
        except Exception:
            pass
        pg.mixer.music.load(path)
        pg.mixer.music.set_volume(max(0.0, min(1.0, volume)))
        pg.mixer.music.play(-1 if loop else 0)

    def stop_music(self, fade_ms: int = 0) -> None:
        """Zatrzymuje muzykę; opcjonalny fade-out w milisekundach."""
        if fade_ms > 0:
            pg.mixer.music.fadeout(fade_ms)
        else:
            pg.mixer.music.stop()

    def pause_music(self) -> None:
        """Pauzuje muzykę."""
        pg.mixer.music.pause()

    def resume_music(self) -> None:
        """Wznawia muzykę po pauzie."""
        pg.mixer.music.unpause()

    def sfx(self, name: str, *, volume: float = 0.8) -> Optional[pg.mixer.Channel]:
        """Odtwarza efekt dźwiękowy (SFX); ładuje i cache'uje jeśli pierwszy raz."""
        sound = self._sound_cache.get(name)
        if sound is None:
            path = self._resolve(name)
            if path is None:
                raise FileNotFoundError(
                    f"Nie znaleziono efektu: {name} (.wav/.mp3/.ogg) w {self.base_dir}"
                )
            sound = pg.mixer.Sound(path)
            self._sound_cache[name] = sound

        sound.set_volume(max(0.0, min(1.0, volume)))
        ch = pg.mixer.find_channel(True)  # znajdź wolny kanał (z wymuszeniem)
        if ch:
            ch.play(sound)
        return ch
