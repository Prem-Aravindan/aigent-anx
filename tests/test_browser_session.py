import os
import tempfile
import unittest
from contextlib import AsyncExitStack
from unittest.mock import patch

import httpx

from pilot0.anx import create_app
from pilot0.browser_session import COOKIE, SESSION_AGE

API_TOKEN = "integration-test-anx-token"
SAME_ORIGIN = {"Sec-Fetch-Site": "same-origin"}
RUN_URL = "/api/v1/runs/00000000-0000-0000-0000-000000000000"
SESSION_URL = "/api/v1/session"


class BrowserSessionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        stack = AsyncExitStack()
        self.addAsyncCleanup(stack.aclose)
        folder = stack.enter_context(tempfile.TemporaryDirectory())
        with patch.dict(os.environ, {"ANX_DB_PATH": f"{folder}/anx.sqlite3", "ANX_API_TOKEN": API_TOKEN}):
            app = create_app()
        await stack.enter_async_context(app.router.lifespan_context(app))
        self.client = await stack.enter_async_context(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://anx.test",
        ))

    async def sign_in(self):
        response = await self.client.post(SESSION_URL, headers={
            **SAME_ORIGIN, "Authorization": f"Bearer {API_TOKEN}",
        })
        self.assertEqual(response.status_code, 204)
        return response

    async def test_remember_and_sign_out(self):
        self.assertEqual((await self.client.get(RUN_URL)).status_code, 401)
        self.assertEqual((await self.client.post(SESSION_URL, headers=SAME_ORIGIN)).status_code, 401)
        response = await self.sign_in()
        header = response.headers["Set-Cookie"]
        self.assertNotIn(API_TOKEN, header)
        for directive in ("HttpOnly", "Secure", "SameSite=strict", "Path=/", f"Max-Age={SESSION_AGE}"):
            self.assertIn(directive, header)
        self.assertNotIn("Domain=", header)
        self.assertEqual((await self.client.get(SESSION_URL)).json(), {"active": True})
        self.assertEqual((await self.client.get(RUN_URL)).status_code, 404)
        self.assertEqual(
            (await self.client.get(RUN_URL, headers={"Authorization": "Bearer wrong"})).status_code, 401,
        )
        self.assertEqual((await self.client.delete(SESSION_URL, headers=SAME_ORIGIN)).status_code, 204)
        self.assertEqual((await self.client.get(SESSION_URL)).json(), {"active": False})
        self.assertEqual((await self.client.get(RUN_URL)).status_code, 401)

    async def test_cookie_writes_require_same_origin(self):
        await self.sign_in()
        endpoint = "/api/v1/runs/from-prompt"
        for site in ("cross-site", "same-site"):
            response = await self.client.post(endpoint, json={"prompt": "Explain"}, headers={"Sec-Fetch-Site": site})
            self.assertEqual(response.status_code, 403)
        self.assertEqual(
            (await self.client.post(endpoint, json={"prompt": "Explain"}, headers=SAME_ORIGIN)).status_code, 422,
        )
        self.assertEqual((await self.client.delete(SESSION_URL)).status_code, 403)

    async def test_cookie_tampering_and_bearer_access(self):
        await self.sign_in()
        value = self.client.cookies.get(COOKIE)
        self.client.cookies.clear()
        changed = value[:-1] + ("a" if value[-1] != "a" else "b")
        self.client.cookies.set(COOKIE, changed)
        self.assertEqual((await self.client.get(RUN_URL)).status_code, 401)
        bearer = {"Authorization": f"Bearer {API_TOKEN}"}
        self.assertEqual((await self.client.get(RUN_URL, headers=bearer)).status_code, 404)

    async def test_session_expires(self):
        with patch("pilot0.browser_session.time", return_value=10_000_000):
            await self.sign_in()
        with patch("pilot0.browser_session.time", return_value=10_000_000 + SESSION_AGE):
            self.assertEqual((await self.client.get(RUN_URL)).status_code, 401)
