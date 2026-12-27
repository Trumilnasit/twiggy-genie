"""Time-of-day and weather context for food suggestions.

Meal period comes from local India time, season from the month, and (only when WEATHER_ENABLED=true)
live weather from Open-Meteo. Any weather failure falls back to the season, so this never breaks a chat.
"""
import logging
import time
from datetime import datetime, timedelta, timezone

from zoneinfo import ZoneInfo
import httpx

from app.config import get_settings

try:
    IST = ZoneInfo("Asia/Kolkata")  # the clock never follows the server's timezone (Render runs in UTC)
except Exception:  # no tz database in a minimal image: India has no daylight saving, so a fixed offset is identical
    IST = timezone(timedelta(hours=5, minutes=30))
log = logging.getLogger(__name__)
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
WEATHER_TIMEOUT_S = 3
WEATHER_TTL_S = 30 * 60
FAILURE_TTL_S = 5 * 60  # a failed lookup is not retried on every message

CITY_COORDS = {
    "Bengaluru": (12.97, 77.59), "Mumbai": (19.08, 72.88), "Delhi": (28.61, 77.21),
    "Hyderabad": (17.39, 78.48), "Pune": (18.52, 73.86), "Chennai": (13.08, 80.27),
}
COLD_BELOW_C, HOT_ABOVE_C = 18, 32
RAIN_CODES = set(range(51, 68)) | set(range(80, 100))  # WMO drizzle, rain, showers, thunderstorm

# The season maps to the weather mood used for hints when there is no live weather.
SEASON_MOOD = {"winter": "cold", "summer": "hot", "monsoon": "rainy", "pleasant": "mild"}
MOOD_HINTS = {
    "cold": "hot soups, hot beverages like chai or coffee, biryani, North Indian curries",
    "hot": "desserts, light and healthy dishes, cool drinks",
    "rainy": "street food snacks like pakoras and samosas, hot chai",
    "mild": "comfort favourites, biryani, South Indian meals",
}
PERIOD_HINTS = {
    "breakfast": "South Indian tiffin like idli and dosa",
    "lunch": "full meals, biryani, thali-style combos",
    "snacks": "street food and light bites",
    "dinner": "North Indian curries with rice or roti, biryani",
    "late night": "quick bites",
}
MOOD_PROMPTS = {
    "cold": "Something warm for lunch",
    "hot": "Suggest something cool and light for this heat",
    "rainy": "Something hot for a rainy day",
    "mild": "Suggest a comfort meal",
}
PERIOD_PROMPTS = {
    "breakfast": "Order a South Indian breakfast",
    "lunch": "Find me a good lunch",
    "snacks": "Find a quick evening snack",
    "dinner": "What should I have for dinner?",
    "late night": "Find a quick late night bite",
}
MOOD_ASKS = {
    "cold": "how about something warm?",
    "hot": "how about something cool and light?",
    "rainy": "how about a hot snack?",
    "mild": "what are you in the mood for?",
}
BUDGET_PROMPT = "Something spicy under Rs 300"

_weather_cache: dict[str, tuple[float, dict | None]] = {}
_last_warned: dict[str, float] = {}  # city -> monotonic time of the last failure warning


def meal_period(hour: int) -> str:
    if 6 <= hour < 11:
        return "breakfast"
    if 11 <= hour < 16:
        return "lunch"
    if 16 <= hour < 19:
        return "snacks"
    if 19 <= hour < 23:
        return "dinner"
    return "late night"


def season(month: int) -> str:
    if month in (12, 1, 2):
        return "winter"
    if month in (3, 4, 5):
        return "summer"
    if month in (6, 7, 8, 9):
        return "monsoon"
    return "pleasant"


def _classify(temperature_c: float, precipitation_mm: float, weather_code: int) -> str:
    if precipitation_mm > 0 or weather_code in RAIN_CODES:
        return "rainy"
    if temperature_c <= COLD_BELOW_C:
        return "cold"
    return "hot" if temperature_c >= HOT_ABOVE_C else "mild"


def _warn_once(city: str, error: Exception) -> None:
    """Make the cause visible in the logs without a warning on every chat message (once per city per 30 min)."""
    if _last_warned.get(city, -WEATHER_TTL_S) + WEATHER_TTL_S <= time.monotonic():
        _last_warned[city] = time.monotonic()
        log.warning("weather lookup failed for %s, using season only: %s: %s", city, type(error).__name__, error)
def fetch_weather(city: str) -> dict | None:
    """Current weather {temperature_c, condition} for the city, cached; None when unavailable or disabled."""
    if not get_settings().weather_enabled or city not in CITY_COORDS:
        return None
    cached = _weather_cache.get(city)
    if cached and cached[0] > time.monotonic():
        return cached[1]
    weather, ttl = None, FAILURE_TTL_S
    try:
        lat, lng = CITY_COORDS[city]
        response = httpx.get(WEATHER_URL, timeout=WEATHER_TIMEOUT_S, params={
            "latitude": lat, "longitude": lng, "current": "temperature_2m,precipitation,weather_code"})
        response.raise_for_status()
        current = response.json()["current"]
        temperature = float(current["temperature_2m"])
        weather = {"temperature_c": round(temperature),
                   "condition": _classify(temperature, float(current["precipitation"]), int(current["weather_code"]))}
        ttl = WEATHER_TTL_S
    except Exception as e:  # network, timeout, bad payload: the season is a good enough guide
        _warn_once(city, e)
    _weather_cache[city] = (time.monotonic() + ttl, weather)
    return weather


def context_for(city: str, now: datetime | None = None) -> dict:
    """Meal period, season, optional live weather and hints for the city at `now` (India time; a naive `now` is IST)."""
    now = now.astimezone(IST) if now and now.tzinfo else (now.replace(tzinfo=IST) if now else datetime.now(IST))
    period, current_season = meal_period(now.hour), season(now.month)
    weather = fetch_weather(city)
    mood = weather["condition"] if weather else SEASON_MOOD[current_season]
    weather_text = f"{mood}, {weather['temperature_c']}°C" if weather else mood
    hints = f"{MOOD_HINTS[mood]}; {PERIOD_HINTS[period]}"
    return {
        "city": city, "now": now, "period": period, "season": current_season, "mood": mood, "weather": weather, "hints": hints,
        "line": (f"Context: it is {now:%A, %-d %B %Y, %-I:%M %p} IST in {city}, {period} time ({current_season}, {weather_text}). "
                 f"Good ideas: {hints}."),
    }


def _headline(info: dict) -> str:
    """Names the real condition when live weather is known ("17°C and cold in Bengaluru right now"), else the season."""
    ask = MOOD_ASKS[info["mood"]]
    if info["weather"]:
        return f"{info['weather']['temperature_c']}°C and {info['mood']} in {info['city']} right now - {ask}"
    return f"It's {info['season']} season in {info['city']} - {ask}"
def suggestions_for(city: str, now: datetime | None = None) -> dict:
    """What GET /api/suggestions returns: a headline and three starter prompts for the chat's empty state."""
    info = context_for(city, now)
    result = {
        "period": info["period"], "season": info["season"], "headline": _headline(info),
        "prompts": [MOOD_PROMPTS[info["mood"]], PERIOD_PROMPTS[info["period"]], BUDGET_PROMPT],
    }
    if info["weather"]:
        result["weather"] = info["weather"]
    return result

SEASON_FEEL = {"winter": "cool and pleasant", "summer": "hot", "monsoon": "rainy", "pleasant": "mild and comfortable"}
PERIOD_OFFERS = {
    "breakfast": "a South Indian breakfast like idli and dosa",
    "lunch": "a North Indian thali or biryani",
    "snacks": "some street food or a hot chai",
    "dinner": "North Indian curries with rice or roti",
    "late night": "a quick late-night bite",
}
MOOD_WORD = {"cold": "warm", "hot": "light and cool", "rainy": "hot", "mild": "comforting"}
PERIOD_NOUN = {"breakfast": "breakfast", "lunch": "lunch", "snacks": "snack", "dinner": "dinner", "late night": "late-night bite"}
def context_answer(city: str, now: datetime | None = None) -> dict:
    """Fixed reply to "how is the weather / what time is it" questions: {text, prompts}. No model involved."""
    info = context_for(city, now)
    when = info["now"]
    text = (f"It's {when:%-I:%M %p} on {when:%A}, {when:%-d %b} in {city}, {info['period']} time. "
            f"It's {info['season']}, so {SEASON_FEEL[info['season']]}")
    if info["weather"]:
        text += f" (live weather: {info['weather']['temperature_c']}°C, {info['weather']['condition']})"
    text += (f". Want me to find a {MOOD_WORD[info['mood']]} {PERIOD_NOUN[info['period']]}, "
             f"like {PERIOD_OFFERS[info['period']]}?")
    return {"text": text, "prompts": suggestions_for(city, now)["prompts"]}
