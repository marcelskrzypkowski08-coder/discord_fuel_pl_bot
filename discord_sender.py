import logging
from datetime import date, datetime
from typing import Optional

import aiohttp
import pytz

logger = logging.getLogger(__name__)

POLAND_TZ = pytz.timezone("Europe/Warsaw")

FUEL_EMOJI = {
    "pb95": "🟢",
    "pb98": "🔵",
    "on": "⚫",
    "lpg": "🟡",
}

FUEL_NAME = {
    "pb95": "Benzyna PB95",
    "pb98": "Benzyna PB98",
    "on": "Diesel (ON)",
    "lpg": "LPG",
}

TREND_EMOJI = {
    "up": "📈",
    "down": "📉",
    "same": "➡️",
}


class DiscordSender:
    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url

    async def send_report(self, prices: dict, previous_prices: Optional[dict]):
        """Buduje i wysyła embed z raportem cen paliw."""
        now_pl = datetime.now(POLAND_TZ)
        today_str = now_pl.strftime("%d.%m.%Y")
        weekday = self._polish_weekday(now_pl.weekday())

        has_error = prices.get("error", False)
        source = prices.get("source", "nieznane")
        region = prices.get("region", "Pomorze")

        fields = []
        price_lines = []

        fuels = ["pb95", "pb98", "on", "lpg"]
        any_price = False

        for fuel in fuels:
            price = prices.get(fuel)
            if price is None:
                continue
            any_price = True

            emoji = FUEL_EMOJI[fuel]
            name = FUEL_NAME[fuel]
            prev = previous_prices.get(fuel) if previous_prices else None
            change_str = self._format_change(price, prev)
            trend_emoji = self._trend_emoji(price, prev)

            price_line = f"{emoji} **{name}**: `{price:.3f} zł/l` {trend_emoji} {change_str}"
            price_lines.append(price_line)

        # Moya promocje
        moya = prices.get("moya_promo", {})
        moya_section = self._build_moya_section(moya)

        # Kolor embeda
        if has_error:
            color = 0xFF4444  # czerwony
        elif moya.get("found"):
            color = 0xFFAA00  # złoty – jest promocja!
        else:
            color = 0x00B4D8  # niebieski

        # Tytuł
        title = f"⛽ Ceny paliw – Pomorze | {weekday}, {today_str}"

        # Opis
        if has_error:
            description = "⚠️ Nie udało się pobrać aktualnych cen. Sprawdź logi."
        elif not any_price:
            description = "⚠️ Brak danych o cenach paliw."
        else:
            description = "\n".join(price_lines)

        # Buduj embed
        embed = {
            "title": title,
            "description": description,
            "color": color,
            "fields": [],
            "footer": {
                "text": f"Źródło: {source} • Región: {region} • Aktualizacja: {now_pl.strftime('%H:%M')}",
            },
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }

        if moya_section:
            embed["fields"].append({
                "name": "🏷️ Promocje Moya",
                "value": moya_section,
                "inline": False,
            })

        if previous_prices:
            embed["fields"].append({
                "name": "📊 Zmiana vs wczoraj",
                "value": self._build_summary_change(prices, previous_prices),
                "inline": False,
            })

        embed["fields"].append({
            "name": "📍 Region",
            "value": "Województwo Pomorskie 🌊",
            "inline": True,
        })
        embed["fields"].append({
            "name": "📅 Data",
            "value": today_str,
            "inline": True,
        })

        payload = {
            "username": "PolishFuelBot 🚗",
            "avatar_url": "https://i.imgur.com/4M34hi2.png",
            "embeds": [embed],
        }

        await self._post_webhook(payload)

    def _format_change(self, current: float, previous: Optional[float]) -> str:
        if previous is None or previous == 0:
            return ""
        diff = current - previous
        diff_gr = round(diff * 100)
        diff_pct = (diff / previous) * 100

        if abs(diff_gr) < 1:
            return "*(bez zmian)*"

        sign = "+" if diff_gr > 0 else ""
        return f"*({sign}{diff_gr} gr | {sign}{diff_pct:.1f}%)*"

    def _trend_emoji(self, current: float, previous: Optional[float]) -> str:
        if previous is None:
            return ""
        diff = current - previous
        if abs(diff) < 0.005:
            return TREND_EMOJI["same"]
        return TREND_EMOJI["up"] if diff > 0 else TREND_EMOJI["down"]

    def _build_moya_section(self, moya: dict) -> str:
        if not moya.get("found"):
            return "❌ Brak aktywnych promocji"

        lines = []
        discount = moya.get("discount_amount")
        if discount:
            lines.append(f"🎉 **Aktywna zniżka: -{discount} gr/l!**")
        for detail in moya.get("details", [])[:3]:
            if detail not in lines:
                lines.append(f"• {detail}")

        return "\n".join(lines) if lines else "✅ Znaleziono promocję – sprawdź aplikację Moya"

    def _build_summary_change(self, prices: dict, previous_prices: dict) -> str:
        lines = []
        for fuel in ["pb95", "pb98", "on", "lpg"]:
            cur = prices.get(fuel)
            prev = previous_prices.get(fuel)
            if cur is None or prev is None:
                continue
            diff_gr = round((cur - prev) * 100)
            if diff_gr == 0:
                continue
            name = FUEL_NAME[fuel]
            emoji = "🔺" if diff_gr > 0 else "🔻"
            sign = "+" if diff_gr > 0 else ""
            lines.append(f"{emoji} {name}: {sign}{diff_gr} gr/l")

        return "\n".join(lines) if lines else "Ceny bez znaczących zmian 😌"

    def _polish_weekday(self, weekday: int) -> str:
        days = ["Poniedziałek", "Wtorek", "Środa", "Czwartek", "Piątek", "Sobota", "Niedziela"]
        return days[weekday]

    async def _post_webhook(self, payload: dict):
        async with aiohttp.ClientSession() as session:
            async with session.post(
                self.webhook_url,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                if resp.status in (200, 204):
                    logger.info(f"✅ Webhook wysłany! Status: {resp.status}")
                else:
                    body = await resp.text()
                    logger.error(f"❌ Błąd webhooka: {resp.status} – {body}")
