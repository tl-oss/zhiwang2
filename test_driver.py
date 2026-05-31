from selenium import webdriver
from selenium.webdriver.edge.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time

options = Options()
options.add_argument("--disable-blink-features=AutomationControlled")
options.add_experimental_option("excludeSwitches", ["enable-automation"])
options.add_experimental_option("useAutomationExtension", False)
options.add_argument("--window-size=1366,768")

driver = webdriver.Edge(options=options)
driver.execute_cdp_cmd(
    "Page.addScriptToEvaluateOnNewDocument",
    {"source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"},
)

try:
    print("Opening CNKI...")
    driver.get("https://kns.cnki.net/")
    time.sleep(5)

    title = driver.title
    print(f"Page title: {title}")

    current_url = driver.current_url
    print(f"Current URL: {current_url}")

    if "安全验证" in driver.page_source or "verify" in current_url.lower():
        print("CAPTCHA detected! Waiting 30 seconds for manual solve...")
        time.sleep(30)
        print(f"After wait, title: {driver.title}")
        print(f"After wait, URL: {driver.current_url}")
    else:
        print("No CAPTCHA, looking for search input...")
        try:
            search_input = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "input#txt_SearchText"))
            )
            print(f"Found search input: {search_input.get_attribute('id')}")
            search_input.clear()
            search_input.send_keys("人工智能")
            time.sleep(1)

            try:
                search_btn = driver.find_element(By.CSS_SELECTOR, "input.search-btn")
                search_btn.click()
            except:
                search_input.send_keys("\n")

            time.sleep(8)
            print(f"Search result URL: {driver.current_url}")
            print(f"Search result title: {driver.title}")

            page_src = driver.page_source
            with open("data/test_result.html", "w", encoding="utf-8") as f:
                f.write(page_src)
            print(f"Page source saved. Length: {len(page_src)}")

            from bs4 import BeautifulSoup
            soup = BeautifulSoup(page_src, "html.parser")
            rows = soup.select("table.result-table-list tbody tr")
            print(f"Found {len(rows)} result rows")

            if rows:
                for i, row in enumerate(rows[:3]):
                    title_tag = row.select_one("td.name a.fz14")
                    if not title_tag:
                        title_tag = row.select_one("td.name a")
                    if title_tag:
                        print(f"  Row {i+1}: {title_tag.get_text(strip=True)[:60]}")
        except Exception as e:
            print(f"Error: {e}")
            with open("data/test_error.html", "w", encoding="utf-8") as f:
                f.write(driver.page_source)

finally:
    driver.quit()
    print("Browser closed.")
