import logging
import re
from datetime import date
from typing import Optional

import aiohttp
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# Regiony Pomorza do szukania
POMERANIAN_CITIES = [
    "Gdańsk", "Gdynia", "Sopot", "Wejherowo", "Rumia", "Reda",
    "Tczew", "Starogard Gdański", "Słupsk", "Lębork", "Chojnice",
    "Kościerzyna", "Malbork", "Człuchów", "Bytów",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pl-PL,pl;q=0.9",
}


class FuelScraper:
    """Scraper pobierający ceny paliw na Pomorzu + promocje Moya."""

    async def get_fuel_prices(self) -> Optional[dict]:
        """Główna metoda – zwraca słownik z cenami i promocjami."""
        async with aiohttp.ClientSession(headers=HEADERS) as session:
            prices = await self._scrape_epetrol(session)
            moya_promo = await self._check_moya_promotions(session)

            if prices:
                prices["moya_promo"] = moya_promo
                prices["fetched_date"] = date.today().isoformat()

            return prices

    # ------------------------------------------------------------------
    # e-petrol.pl – średnie ceny dla woj. pomorskiego
    # ------------------------------------------------------------------
    async def _scrape_epetrol(self, session: aiohttp.ClientSession) -> Optional[dict]:
        """Pobiera średnie ceny paliw dla woj. pomorskiego z e-petrol.pl."""
        url = "https://www.e-petrol.pl/paliwa/wojewodztwo/pomorskie"
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=20)) as resp:
                if resp.status != 200:
                    logger.warning(f"e-petrol.pl zwrócił status {resp.status}")
                    return await self._scrape_tankuj(session)

                html = await resp.text()
                return self._parse_epetrol(html)

        except Exception as e:
            logger.warning(f"Błąd e-petrol.pl: {e} – próbuję tankuj.pl")
            return await self._scrape_tankuj(session)

    def _parse_epetrol(self, html: str) -> Optional[dict]:
        soup = BeautifulSoup(html, "html.parser")
        prices = {}

        # Tabela z cenami na e-petrol.pl
        fuel_map = {
            "pb95": ["pb95", "benzyna 95", "e5"],
            "pb98": ["pb98", "benzyna 98", "e10"],
            "on": ["diesel", "on", "olej napędowy"],
            "lpg": ["lpg", "autogas"],
        }

        rows = soup.select("table tr, .fuel-price-row, [class*='price']")
        for row in rows:
            text = row.get_text(" ", strip=True).lower()
            price_match = re.search(r"(\d{1,2}[.,]\d{2,3})", text)
            if not price_match:
                continue

            price_str = price_match.group(1).replace(",", ".")
            try:
                price = float(price_str)
                if not (3.0 <= price <= 10.0):  # sanity check
                    continue
            except ValueError:
                continue

            for fuel_key, keywords in fuel_map.items():
                if any(kw in text for kw in keywords) and fuel_key not in prices:
                    prices[fuel_key] = price
                    break

        # Fallback – szukaj w divach z cenami
        if not prices:
            prices = self._parse_epetrol_divs(soup)

        if len(prices) >= 2:
            logger.info(f"✅ e-petrol.pl: {prices}")
            return {"source": "e-petrol.pl", "region": "Pomorze", **prices}

        return None

    def _parse_epetrol_divs(self, soup: BeautifulSoup) -> dict:
        prices = {}
        for tag in soup.find_all(string=re.compile(r"\d[.,]\d{2,3}")):
            parent = tag.parent
            context = (parent.get_text(" ", strip=True) if parent else "").lower()
            price_match = re.search(r"(\d{1,2}[.,]\d{2,3})", context)
            if not price_match:
                continue
            try:
                price = float(price_match.group(1).replace(",", "."))
                if not (3.0 <= price <= 10.0):
                    continue
            except ValueError:
                continue

            if any(k in context for k in ["pb95", "95", "e5"]) and "pb95" not in prices:
                prices["pb95"] = price
            elif any(k in context for k in ["pb98", "98"]) and "pb98" not in prices:
                prices["pb98"] = price
            elif any(k in context for k in ["diesel", " on ", "napędowy"]) and "on" not in prices:
                prices["on"] = price
            elif "lpg" in context and "lpg" not in prices:
                prices["lpg"] = price

        return prices

    # ------------------------------------------------------------------
    # tankuj.pl – fallback
    # ------------------------------------------------------------------
    async def _scrape_tankuj(self, session: aiohttp.ClientSession) -> Optional[dict]:
        """Fallback – tankuj.pl dla województwa pomorskiego."""
        url = "https://tankuj.pl/ceny-paliw/woj-pomorskie/"
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=20)) as resp:
                if resp.status != 200:
                    logger.warning(f"tankuj.pl zwrócił status {resp.status}")
                    return self._get_fallback_prices()

                html = await resp.text()
                return self._parse_tankuj(html)

        except Exception as e:
            logger.warning(f"Błąd tankuj.pl: {e}")
            return self._get_fallback_prices()

    def _parse_tankuj(self, html: str) -> Optional[dict]:
        soup = BeautifulSoup(html, "html.parser")
        prices = {}

        # tankuj.pl używa tabel z klasami
        for row in soup.select("tr, .price-row"):
            cells = row.find_all(["td", "th"])
            if len(cells) < 2:
                continue
            label = cells[0].get_text(strip=True).lower()
            price_text = cells[1].get_text(strip=True).replace(",", ".")
            price_match = re.search(r"(\d{1,2}\.\d{2,3})", price_text)
            if not price_match:
                continue
            try:
                price = float(price_match.group(1))
                if not (3.0 <= price <= 10.0):
                    continue
            except ValueError:
                continue

            if any(k in label for k in ["pb95", "95", "e5"]):
                prices["pb95"] = price
            elif any(k in label for k in ["pb98", "98"]):
                prices["pb98"] = price
            elif any(k in label for k in ["diesel", "on"]):
                prices["on"] = price
            elif "lpg" in label:
                prices["lpg"] = price

        if len(prices) >= 2:
            logger.info(f"✅ tankuj.pl: {prices}")
            return {"source": "tankuj.pl", "region": "Pomorze", **prices}

        return self._get_fallback_prices()

    def _get_fallback_prices(self) -> dict:
        """Ostateczny fallback – szacunkowe ceny jako placeholder."""
        logger.warning("⚠️ Używam fallback prices (brak danych online)")
        return {
            "source": "brak danych",
            "region": "Pomorze",
            "pb95": None,
            "pb98": None,
            "on": None,
            "lpg": None,
            "error": True,
        }

    # ------------------------------------------------------------------
    # Moya – promocje / karty lojalnościowe
    # ------------------------------------------------------------------
    async def _check_moya_promotions(self, session: aiohttp.ClientSession) -> dict:
        """Sprawdza aktualne promocje na stacjach Moya."""
        promos = {
            "found": False,
            "details": [],
            "discount_amount": None,
        }

        sources = [
            ("moya_website", self._check_moya_website),
            ("moya_app_page", self._check_moya_app_page),
        ]

        for name, checker in sources:
            try:
                result = await checker(session)
                if result["found"]:
                    promos.update(result)
                    logger.info(f"✅ Znaleziono promocję Moya ({name}): {result}")
                    return promos
            except Exception as e:
                logger.debug(f"Sprawdzenie {name} nieudane: {e}")

        return promos

    async def _check_moya_website(self, session: aiohttp.ClientSession) -> dict:
        url = "https://www.moya.pl/promocje"
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            if resp.status != 200:
                return {"found": False, "details": []}
            html = await resp.text()
            return self._parse_moya_promos(html)

    async def _check_moya_app_page(self, session: aiohttp.ClientSession) -> dict:
        url = "https://www.moya.pl/aplikacja"
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            if resp.status != 200:
                return {"found": False, "details": []}
            html = await resp.text()
            return self._parse_moya_promos(html)

    def _parse_moya_promos(self, html: str) -> dict:
        soup = BeautifulSoup(html, "html.parser")
        text = soup.get_text(" ", strip=True)

        promos = {"found": False, "details": [], "discount_amount": None}

        # Szukaj wzorców: -X gr, -X groszy, obniżka X gr
        discount_patterns = [
            r"[-−]\s*(\d{1,3})\s*gr(?:oszy)?",
            r"obniżk[aię]\s+(\d{1,3})\s*gr",
            r"taniej\s+o\s+(\d{1,3})\s*gr",
            r"(\d{1,3})\s*gr\s+taniej",
            r"rabat\s+(\d{1,3})\s*gr",
            r"zniżk[aię]\s+(\d{1,3})\s*gr",
        ]

        for pattern in discount_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                promos["found"] = True
                amount = max(int(m) for m in matches)
                promos["discount_amount"] = amount
                promos["details"].append(f"-{amount} gr/l na paliwo (Moya)")
                break

        # Szukaj ogólnych słów kluczowych
        promo_keywords = ["promocja", "wyprzedaż", "okazja", "obniżka", "taniej", "rabat", "zniżka", "oferta"]
        fuel_keywords = ["paliwo", "benzyna", "diesel", "lpg", "pb95", "pb98"]

        for sentence in re.split(r"[.!?\n]", text):
            s_lower = sentence.lower()
            if any(pk in s_lower for pk in promo_keywords) and any(fk in s_lower for fk in fuel_keywords):
                clean = sentence.strip()
                if 10 < len(clean) < 200 and clean not in promos["details"]:
                    promos["found"] = True
                    promos["details"].append(clean[:150])
                    if len(promos["details"]) >= 3:
                        break

        return promos
