import os
import time

import pytest
import pytest_html
import requests
from selenium import webdriver

APP_URL = os.environ.get("APP_URL", "http://localhost:5000")
SELENIUM_URL = os.environ.get("SELENIUM_URL", "http://localhost:4444")
SHOTS = os.path.join(os.path.dirname(__file__), "screenshots")


def wait_for(url, seconds=120):
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            if requests.get(url, timeout=3).ok:
                return
        except requests.RequestException:
            pass
        time.sleep(2)
    raise RuntimeError(f"{url} not ready after {seconds}s")


@pytest.fixture(scope="session")
def app_url():
    wait_for(f"{APP_URL}/health")
    return APP_URL


@pytest.fixture
def driver(app_url):
    local = SELENIUM_URL == "local"   # SELENIUM_URL=local -> local Edge instead of the Grid container
    opts = webdriver.EdgeOptions() if local else webdriver.ChromeOptions()
    opts.add_argument("--headless=new")
    opts.add_argument("--window-size=1280,900")
    if local:
        d = webdriver.Edge(options=opts)
    else:
        wait_for(f"{SELENIUM_URL}/status")
        d = webdriver.Remote(command_executor=SELENIUM_URL, options=opts)
    d.implicitly_wait(5)
    yield d
    d.quit()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Save a screenshot of the browser whenever a test fails."""
    outcome = yield
    rep = outcome.get_result()
    d = item.funcargs.get("driver")
    if rep.when == "call" and rep.failed and d:
        os.makedirs(SHOTS, exist_ok=True)
        path = os.path.join(SHOTS, f"{item.name}.png")
        d.save_screenshot(path)
        rep.extras = getattr(rep, "extras", []) + [pytest_html.extras.png(d.get_screenshot_as_base64())]
