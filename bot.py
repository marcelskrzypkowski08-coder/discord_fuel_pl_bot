import asyncio
import json
import logging
import os
from datetime import datetime, date

import aiohttp
import pytz
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from scraper import FuelScraper
from discord_sender import DiscordSender
from storage import PriceStorage

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

DISCORD_WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "")
POLAND_TZ = pytz.timezone("Europe/Warsaw")


async def run_daily_report():
    logger.info("🔄 Uruchamiam dzienny raport cen paliw...")

    storage = PriceStorage()
    scraper = FuelScraper()
    sender = DiscordSender(DISCORD_WEBHOOK_URL)

    try:
        prices = await scraper.get_fuel_prices()
        if not prices:
            logger.error("❌ Nie udało się pobrać cen paliw!")
            return

        previous_prices = storage.load_previous_prices()
        storage.save_prices(prices)

        await sender.send_report(prices, previous_prices)
        logger.info("✅ Raport wysłany pomyślnie!")

    except Exception as e:
        logger.exception(f"❌ Błąd podczas generowania raportu: {e}")


async def main():
    if not DISCORD_WEBHOOK_URL:
        logger.error("❌ Brak zmiennej DISCORD_WEBHOOK_URL!")
        return

    scheduler = AsyncIOScheduler(timezone=POLAND_TZ)

    # Codziennie o 6:00 czasu polskiego
    scheduler.add_job(
        run_daily_report,
        trigger="cron",
        hour=6,
        minute=0,
        id="daily_fuel_report",
    )

    scheduler.start()
    logger.info("⏰ Scheduler uruchomiony – raport wysyłany codziennie o 06:00 (PL)")

    # Opcjonalne: wyślij raport od razu przy starcie (ustaw RUN_ON_START=true)
    if os.environ.get("RUN_ON_START", "false").lower() == "true":
        logger.info("🚀 RUN_ON_START=true – wysyłam raport natychmiast...")
        await run_daily_report()

    # Trzymaj aplikację przy życiu
    try:
        while True:
            await asyncio.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
        logger.info("Bot zatrzymany.")


if __name__ == "__main__":
    asyncio.run(main())
