import os

from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("ANGEL_API_KEY")
CLIENT_ID = os.getenv("ANGEL_CLIENT_ID")
PIN = os.getenv("ANGEL_PIN")
TOTP_SECRET = os.getenv("ANGEL_TOTP_SECRET")

INSTRUMENT_MASTER_URL = os.getenv(
    "INSTRUMENT_MASTER_URL",
    "https://margincalculator.angelone.in/OpenAPI_File/files/OpenAPIScripMaster.json",
)
INSTRUMENT_CACHE_PATH = os.path.join(os.path.dirname(__file__), "data", "instruments.json")
INSTRUMENT_CACHE_MAX_AGE_HOURS = float(os.getenv("INSTRUMENT_CACHE_MAX_AGE_HOURS", "24"))

PAPER_TRADING = os.getenv("PAPER_TRADING", "true").lower() == "true"

MAX_DAILY_LOSS = float(os.getenv("MAX_DAILY_LOSS", "2000"))
MAX_TRADES_PER_DAY = int(os.getenv("MAX_TRADES_PER_DAY", "5"))
RISK_PER_TRADE = float(os.getenv("RISK_PER_TRADE", "500"))

SMARTAPI_WS_URL = "wss://smartapisocket.angelone.in/smart-stream"

LOG_DIR = os.path.join(os.path.dirname(__file__), "logs")
DB_PATH = os.path.join(os.path.dirname(__file__), "database", "trading.db")

REQUIRED_SETTINGS = ["API_KEY", "CLIENT_ID", "PIN", "TOTP_SECRET"]


def validate_config():
    missing = [name for name in REQUIRED_SETTINGS if not globals().get(name)]
    if missing:
        raise RuntimeError(
            f"Missing required settings in .env: {', '.join(missing)}. "
            "Copy .env.example to .env and fill in your credentials."
        )
