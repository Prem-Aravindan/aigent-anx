"""Short-lived browser credentials derived from the configured ANX access token."""

import hmac
import re
from secrets import token_hex
from time import time

from fastapi import HTTPException, Request, Response

COOKIE = "__Host-anx-session"
SESSION_AGE = 30 * 24 * 60 * 60
SESSION_VALUE = re.compile(r"([0-9]{1,12}\.[0-9a-f]{32})\.([0-9a-f]{64})")
COOKIE_OPTIONS = {"path": "/", "httponly": True, "secure": True, "samesite": "strict"}


def require_same_origin(request: Request) -> None:
    if request.headers.get("sec-fetch-site") != "same-origin":
        raise HTTPException(403, "Open Scenario Studio directly and try again.")


class BrowserSession:
    def __init__(self, api_token: str | None):
        self.key = api_token.encode() if api_token else None

    def _sign(self, payload: str) -> str:
        return hmac.digest(self.key, f"anx-browser-session/v1:{payload}".encode("ascii"), "sha256").hex()

    def active(self, request: Request) -> bool:
        if not self.key:
            return False
        match = SESSION_VALUE.fullmatch(request.cookies.get(COOKIE, ""))
        if not match:
            return False
        payload, signature = match.groups()
        expires = int(payload.split(".", 1)[0])
        return expires > time() and hmac.compare_digest(signature, self._sign(payload))

    def remember(self, response: Response) -> None:
        if self.key:
            payload = f"{int(time()) + SESSION_AGE}.{token_hex(16)}"
            response.set_cookie(
                COOKIE, f"{payload}.{self._sign(payload)}", max_age=SESSION_AGE, **COOKIE_OPTIONS,
            )

    def forget(self, response: Response) -> None:
        response.delete_cookie(COOKIE, **COOKIE_OPTIONS)
