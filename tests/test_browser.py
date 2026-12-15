import os
import socket
import subprocess
import sys
import time

import pytest
from playwright.sync_api import sync_playwright


@pytest.mark.skipif(
    os.getenv("RUN_BROWSER_TESTS") != "1",
    reason="Set RUN_BROWSER_TESTS=1 in an environment that permits Chrome",
)
def test_browser_flow(tmp_path):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    os.environ.setdefault("JWT_SECRET_KEY", "browser-test-only-secret-123456789012345")
    env = {**os.environ, "DATABASE_URL": f"sqlite+aiosqlite:///{tmp_path}/browser.db"}
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], env=env, check=True
    )
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--port", str(port)],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(100):
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                    break
            except OSError:
                time.sleep(0.05)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                channel=os.getenv("BROWSER_CHANNEL", "chrome"), headless=True
            )
            page = browser.new_page()
            page.goto(f"http://127.0.0.1:{port}")
            page.locator("#login [name=login]").fill("browser-user")
            page.locator("#login [name=password]").fill("password123")
            page.locator("#register").click()
            page.get_by_text("Аккаунт создан. Нажмите «Войти».").wait_for()
            page.locator("#login button").filter(has_text="Войти").click()
            page.locator("#dashboard").wait_for(state="visible")
            page.locator("#wallet [name=name]").fill("cash")
            page.locator("#wallet button").click()
            page.get_by_text("Кошелёк создан", exact=True).wait_for()
            page.locator("#operation [name=wallet_name]").fill("cash")
            page.locator("#operation [name=amount]").fill("12.34")
            page.locator("#operation button").click()
            page.get_by_text("Операция сохранена", exact=True).wait_for()
            assert "12.34" in page.locator("#balance").inner_text()
            assert "cash" in page.locator("#history").inner_text()
            page.locator("#logout").click()
            page.locator("#auth").wait_for(state="visible")
            browser.close()
    finally:
        process.terminate()
        process.wait(timeout=10)
