# ⛽ Fuel Price Bot – Ceny paliw na Pomorzu → Discord

Bot wysyła codziennie o **06:00 czasu polskiego** raport cen paliw dla **województwa pomorskiego** na kanał Discord.

## 📋 Co robi?

- 📊 **Ceny paliw** (PB95, PB98, Diesel, LPG) – średnie dla Pomorza
- 📈 **Zmiana vs poprzedni dzień** – różnica w groszach i procentach
- 🏷️ **Promocje Moya** – automatycznie wykrywa zniżki (np. -30 gr/l)
- ⏰ **Scheduler** – codziennie o 06:00 polskiego czasu (Europe/Warsaw)
- 💾 **Historia** – zapisuje ceny lokalnie do porównań

## 🚀 Deployment na Railway

### 1. Fork / Clone repozytorium

```bash
git clone https://github.com/TWOJ_USER/fuel-bot.git
cd fuel-bot
```

### 2. Utwórz webhook Discord

1. Wejdź na swój serwer Discord
2. **Ustawienia kanału** → **Integracje** → **Webhooki**
3. Kliknij **Nowy webhook** → nadaj nazwę → **Kopiuj URL webhooka**

### 3. Deploy na Railway

1. Idź na [railway.app](https://railway.app) i zaloguj się
2. Kliknij **New Project** → **Deploy from GitHub repo**
3. Wybierz swoje repozytorium
4. W zakładce **Variables** dodaj:

| Zmienna | Wartość |
|---------|---------|
| `DISCORD_WEBHOOK_URL` | `https://discord.com/api/webhooks/...` |
| `RUN_ON_START` | `true` *(opcjonalne – wyślij raport od razu)* |

5. Railway automatycznie wykryje `railway.toml` i uruchomi bota.

### 4. Lokalne testowanie

```bash
pip install -r requirements.txt
cp .env.example .env
# Uzupełnij .env swoim webhook URL
RUN_ON_START=true python bot.py
```

## 📁 Struktura plików

```
fuel-bot/
├── bot.py              # Główna aplikacja + scheduler
├── scraper.py          # Scraper cen (e-petrol.pl / tankuj.pl) + Moya
├── discord_sender.py   # Wysyłanie embedów na Discord
├── storage.py          # Historia cen (JSON)
├── requirements.txt    # Zależności Python
├── railway.toml        # Konfiguracja Railway
├── .env.example        # Przykład zmiennych środowiskowych
└── .gitignore
```

## 🔧 Zmienne środowiskowe

| Zmienna | Wymagana | Opis |
|---------|----------|------|
| `DISCORD_WEBHOOK_URL` | ✅ TAK | URL webhooka Discord |
| `RUN_ON_START` | ❌ NIE | `true` = wyślij raport przy starcie |
| `STORAGE_FILE` | ❌ NIE | Ścieżka do pliku historii (domyślnie: `prices_history.json`) |

## 📸 Przykład wiadomości na Discord

```
⛽ Ceny paliw – Pomorze | Czwartek, 07.05.2026

🟢 Benzyna PB95:  6.249 zł/l  📉 (-3 gr | -0.5%)
🔵 Benzyna PB98:  6.799 zł/l  ➡️
⚫ Diesel (ON):   6.159 zł/l  📉 (-2 gr | -0.3%)
🟡 LPG:           3.029 zł/l  📈 (+1 gr | +0.3%)

🏷️ Promocje Moya
🎉 Aktywna zniżka: -30 gr/l!

📊 Zmiana vs wczoraj
🔻 Benzyna PB95: -3 gr/l
🔻 Diesel (ON): -2 gr/l
```

## ⚠️ Uwagi

- Historia cen jest przechowywana w pliku `prices_history.json` – na Railway jest ona **resetowana przy każdym deploy**. Jeśli chcesz trwałą historię, użyj Railway Volume lub bazy danych.
- Scraper pobiera dane z publicznych serwisów (e-petrol.pl, tankuj.pl). Jeśli serwisy zmienią strukturę HTML, może być konieczna aktualizacja `scraper.py`.

## 📝 Licencja

MIT
