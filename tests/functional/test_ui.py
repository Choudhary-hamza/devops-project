"""End-to-end user workflows through the real UI (frontend -> users/orders -> Postgres)."""
import uuid

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select


def add_user(driver, app_url, name):
    driver.get(app_url)
    driver.find_element(By.ID, "user-name").send_keys(name)
    driver.find_element(By.ID, "add-user").click()


def test_home_page_loads(driver, app_url):
    driver.get(app_url)
    assert driver.title == "MicroShop"
    assert driver.find_element(By.ID, "users-table").is_displayed()
    assert driver.find_element(By.ID, "orders-table").is_displayed()


def test_add_user_workflow(driver, app_url):
    name = f"user-{uuid.uuid4().hex[:6]}"
    add_user(driver, app_url, name)
    assert "added" in driver.find_element(By.ID, "message").text
    assert name in driver.find_element(By.ID, "users-table").text


def test_place_order_workflow(driver, app_url):
    """Frontend -> orders-svc -> users-svc (validation) -> database."""
    name, item = f"buyer-{uuid.uuid4().hex[:6]}", f"item-{uuid.uuid4().hex[:6]}"
    add_user(driver, app_url, name)
    Select(driver.find_element(By.ID, "order-user")).select_by_visible_text(name)
    driver.find_element(By.ID, "order-item").send_keys(item)
    qty = driver.find_element(By.ID, "order-qty")
    qty.clear()
    qty.send_keys("3")
    driver.find_element(By.ID, "place-order").click()
    assert "placed" in driver.find_element(By.ID, "message").text
    row = driver.find_element(By.XPATH, f"//table[@id='orders-table']//tr[td[text()='{item}']]")
    assert name in row.text and "3" in row.text


def test_order_report_page(driver, app_url):
    driver.get(app_url)
    driver.find_element(By.ID, "stats-link").click()
    assert '"orders"' in driver.page_source


def test_version_shown(driver, app_url):
    driver.get(app_url)
    assert driver.find_element(By.ID, "version").text.startswith("version ")
