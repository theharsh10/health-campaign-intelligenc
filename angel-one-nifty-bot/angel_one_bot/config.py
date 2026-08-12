import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Config:
    """Angel One SmartAPI credentials, loaded from environment variables.

    Never hardcode these values. Set them in your shell environment or in a
    local .env file (see .env.example) that is excluded from version control.
    """

    api_key: str
    client_id: str
    password: str
    totp_secret: str

    @classmethod
    def from_env(cls) -> "Config":
        required = {
            "ANGEL_API_KEY": "api_key",
            "ANGEL_CLIENT_ID": "client_id",
            "ANGEL_PASSWORD": "password",
            "ANGEL_TOTP_SECRET": "totp_secret",
        }
        values = {}
        missing = []
        for env_var, field in required.items():
            value = os.environ.get(env_var)
            if not value:
                missing.append(env_var)
            values[field] = value
        if missing:
            raise EnvironmentError(
                f"Missing required environment variables: {', '.join(missing)}. "
                "Set them in your environment or a local .env file (see .env.example)."
            )
        return cls(**values)
