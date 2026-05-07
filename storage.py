import json
import logging
import os
from datetime import date, timedelta
from typing import Optional

logger = logging.getLogger(__name__)

STORAGE_FILE = os.environ.get("STORAGE_FILE", "prices_history.json")


class PriceStorage:
    """Przechowuje historię cen paliw w pliku JSON."""

    def __init__(self, filepath: str = STORAGE_FILE):
        self.filepath = filepath

    def save_prices(self, prices: dict):
        """Zapisuje dzisiejsze ceny do historii."""
        history = self._load_history()
        today = date.today().isoformat()

        entry = {
            "pb95": prices.get("pb95"),
            "pb98": prices.get("pb98"),
            "on": prices.get("on"),
            "lpg": prices.get("lpg"),
            "source": prices.get("source"),
        }
        history[today] = entry

        # Zachowaj tylko ostatnie 30 dni
        if len(history) > 30:
            sorted_keys = sorted(history.keys())
            for old_key in sorted_keys[:-30]:
                del history[old_key]

        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(history, f, ensure_ascii=False, indent=2)
            logger.info(f"💾 Ceny zapisane ({today})")
        except Exception as e:
            logger.error(f"❌ Błąd zapisu cen: {e}")

    def load_previous_prices(self) -> Optional[dict]:
        """Zwraca ceny z poprzedniego dnia roboczego."""
        history = self._load_history()
        if not history:
            return None

        today = date.today().isoformat()
        # Znajdź ostatni wpis przed dzisiaj
        sorted_keys = sorted(history.keys(), reverse=True)
        for key in sorted_keys:
            if key < today:
                logger.info(f"📅 Poprzednie ceny z: {key}")
                return history[key]

        return None

    def _load_history(self) -> dict:
        if not os.path.exists(self.filepath):
            return {}
        try:
            with open(self.filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            logger.warning(f"⚠️ Błąd odczytu historii: {e}")
            return {}
