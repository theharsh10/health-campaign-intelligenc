import pyotp
from SmartApi import SmartConnect

import config
from monitoring.logger import get_logger

logger = get_logger()


class AngelSession:
    """Holds the authenticated SmartConnect client and session tokens."""

    def __init__(self):
        self.api = None
        self.auth_token = None
        self.refresh_token = None
        self.feed_token = None

    def login(self):
        config.validate_config()

        self.api = SmartConnect(api_key=config.API_KEY)

        # Angel One's TOTP is a time-limited 6-digit code derived from the
        # secret, not the secret itself — it must be regenerated on every
        # login attempt via pyotp, right before calling generateSession.
        totp = pyotp.TOTP(config.TOTP_SECRET).now()

        session = self.api.generateSession(config.CLIENT_ID, config.PIN, totp)

        if not session or not session.get("status"):
            logger.error("Login failed: %s", session)
            raise RuntimeError(f"SmartAPI login failed: {session}")

        # SmartConnect.generateSession() actually returns the getProfile()
        # response with jwtToken/refreshToken/feedToken merged into it —
        # and it stores the jwtToken there with a "Bearer " prefix already
        # applied. Pulling from smart_api.access_token instead gives the
        # raw JWT, which is what SmartWebSocketV2's Authorization header
        # needs; using the prefixed value would break the socket auth.
        self.auth_token = self.api.access_token
        self.refresh_token = self.api.refresh_token
        self.feed_token = self.api.getfeedToken()

        logger.info("Login successful for client %s", config.CLIENT_ID)
        return self

    def verify(self):
        """Confirms the session is usable by fetching the profile."""
        profile = self.api.getProfile(self.refresh_token)
        if not profile or not profile.get("status"):
            raise RuntimeError(f"Profile check failed: {profile}")
        logger.info("Profile verified: %s", profile["data"].get("name"))
        return profile

    def logout(self):
        if self.api:
            self.api.terminateSession(config.CLIENT_ID)
            logger.info("Session terminated")


if __name__ == "__main__":
    session = AngelSession().login()
    session.verify()
