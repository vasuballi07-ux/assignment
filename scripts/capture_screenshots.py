"""Capture the two submission screenshots while the local server is running."""
import base64
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
#s

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "screenshots"
DEST.mkdir(exist_ok=True)


def save_full_page(driver, name):
    data = driver.execute_cdp_cmd(
        "Page.captureScreenshot",
        {"format": "png", "captureBeyondViewport": True},
    )["data"]
    (DEST / name).write_bytes(base64.b64decode(data))


options = Options()
options.add_argument("--headless=new")
options.add_argument("--window-size=1440,1000")
options.add_argument("--hide-scrollbars")
driver = webdriver.Chrome(options=options)
try:
    driver.get("http://127.0.0.1:8000/login/")
    driver.find_element(By.NAME, "username").send_keys("coach")
    driver.find_element(By.NAME, "password").send_keys("upskill-demo-2026")
    driver.find_element(By.CSS_SELECTOR, ".login-card button").click()
    WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.CSS_SELECTOR, ".workspace")))
    save_full_page(driver, "coach-overview.png")
    driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
        "width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True,
    })
    driver.find_element(By.PARTIAL_LINK_TEXT, "demo learner").click()
    WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.CSS_SELECTOR, ".recommend-card")))
    save_full_page(driver, "mobile-recommendation.png")
finally:
    driver.quit()
