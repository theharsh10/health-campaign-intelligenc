import os

from logzero import logfile, logger

from config import LOG_DIR

os.makedirs(LOG_DIR, exist_ok=True)
logfile(os.path.join(LOG_DIR, "trading_bot.log"), maxBytes=5_000_000, backupCount=5)


def get_logger():
    return logger
