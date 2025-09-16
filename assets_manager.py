# assets_manager.py
# -------------------------------------------------------------------
# AssetManager – prosty loader i cache grafik:
# - wyszukuje pliki graficzne w katalogu assets/images,
# - obsługuje rozszerzenia .png / .jpg / .jpeg / .webp,
# - ładuje i skaluje obrazy,
# - przechowuje w pamięci podręcznej (cache), aby nie ładować ponownie.
# -------------------------------------------------------------------

import os
import pygame as pg
from typing import Optional, Dict, Tuple


class AssetManager:
    """Zarządza ładowaniem i cache'owaniem grafik dla gry."""

    def __init__(self, base_dir: str = "assets/images") -> None:
        self.base_dir = base_dir
        self._images: Dict[Tuple[str, Optional[Tuple[int, int]]], pg.Surface] = {}  # pamięć podręczna

    def _resolve(self, name: str) -> Optional[str]:
        """Zwraca pełną ścieżkę do pliku graficznego (szuka kilku rozszerzeń)."""
        base, ext = os.path.splitext(name)
        if ext:
            p = name if os.path.isabs(name) else os.path.join(self.base_dir, name)
            return p if os.path.exists(p) else None
        for e in (".png", ".jpg", ".jpeg", ".webp"):
            p = os.path.join(self.base_dir, name + e)
            if os.path.exists(p):
                return p
        return None

    def image(self, name: str, *, size: Optional[Tuple[int, int]] = None) -> pg.Surface:
        """Ładuje obrazek (jeśli nie ma go w cache), ewentualnie skaluje i zwraca."""
        key = (name, size)
        if key in self._images:
            return self._images[key]

        path = self._resolve(name)
        if path is None:
            raise FileNotFoundError(
                f"Nie znaleziono obrazka: {name} w {self.base_dir} "
                f"(szukano .png/.jpg/.jpeg/.webp)"
            )

        surf = pg.image.load(path).convert_alpha()
        if size is not None:
            surf = pg.transform.scale(surf, size)

        self._images[key] = surf
        return surf
