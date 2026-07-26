"""Odcina testy od prawdziwego `.env`.

`Settings` czyta `.env` z katalogu repo (pydantic-settings), wiec na maszynie, na
ktorej backend jest realnie skonfigurowany — a to teraz norma, bo glowne konto
admina bootstrapuje sie wlasnie z `.env` — suite widzialby produkcyjne wartosci
(klucze API, backend storage, sciezki bibliteki) zamiast domyslnych i failowal.

Przebudowujemy wiec wspoldzielony singleton `settings` z samych domyslnych
wartosci + zmiennych srodowiskowych (bez pliku `.env`), zanim ktorykolwiek modul
aplikacji go odczyta. Testy, ktore potrzebuja innej konfiguracji, i tak podaja ja
jawnie (`Settings(...)` albo `dependency_overrides`).
"""
from __future__ import annotations

from app.core import config

config.Settings.model_config["env_file"] = None
# Podmiana w miejscu: modules robia `from app.core.config import settings`, wiec
# trzymaja referencje do tego konkretnego obiektu.
config.settings.__dict__.update(config.Settings().__dict__)
