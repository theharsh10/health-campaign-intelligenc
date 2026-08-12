import logging

import pyotp
from SmartApi import SmartConnect

from .config import Config

logger = logging.getLogger(__name__)


class AngelOneSession:
    """Wraps Angel One SmartAPI login and holds the resulting session tokens.

    Flow: API Key + Client ID + Password/PIN + TOTP -> generateSession() ->
    jwtToken (auth token) + refreshToken + feedToken.
    """

    def __init__(self, config: Config):
        self.config = config
        self.smart_api = SmartConnect(api_key=config.api_key)
        self.auth_token = None
        self.refresh_token = None
        self.feed_token = None

    def login(self) -> dict:
        totp = pyotp.TOTP(self.config.totp_secret).now()
        data = self.smart_api.generateSession(
            self.config.client_id,
            self.config.password,
            totp,
        )
        if not data.get("status"):
            raise RuntimeError(f"Angel One login failed: {data.get('message')}")

        session = data["data"]
        self.auth_token = session["jwtToken"]
        self.refresh_token = session["refreshToken"]
        self.feed_token = self.smart_api.getfeedToken()
        logger.info("Angel One session established for client %s", self.config.client_id)
        return session

    def logout(self) -> None:
        if self.auth_token:
            self.smart_api.terminateSession(self.config.client_id)
            logger.info("Angel One session terminated for client %s", self.config.client_id)
