"""
CNKI 知网搜索结果爬虫 (Selenium 版)
=====================================
使用方法:
  1. 激活虚拟环境:
     Windows:  venv\Scripts\activate
  2. 修改下方 ========== 用户配置区 ========== 中的参数
  3. 运行脚本:
     python cnki_spider.py

工作原理:
  使用 Selenium 控制 Edge 浏览器模拟真人操作，
  自动输入关键词、点击搜索、提取结果。
  如遇到验证码，脚本会暂停等你手动通过后按回车继续。

可配置项:
  KEYWORD    - 搜索关键词
  START_PAGE - 起始页码（断点续爬时修改此项即可）
  END_PAGE   - 结束页码（含）
  DELAY      - 每次翻页操作之间的休息秒数（避免被封）
  DELIMITER  - 输出文件的字段分隔符（默认逗号，兼容 CSV）
  HEADLESS   - 是否无头模式运行（False=显示浏览器窗口，方便处理验证码）

依赖安装:
  venv\Scripts\pip install selenium beautifulsoup4
"""

import os
import sys
import time
import datetime
import re

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.edge.service import Service
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    WebDriverException,
)
from bs4 import BeautifulSoup

# ==========================================================
#                      用户配置区
# ==========================================================

KEYWORD = "人工智能"
START_PAGE = 1
END_PAGE = 1
DELAY = 5.0
DELIMITER = ","
HEADLESS = False

# ==========================================================
#                      以下为程序逻辑
# ==========================================================

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
CNKI_HOME = "https://kns.cnki.net/"

FIELDS = [
    "序号", "标题", "作者", "来源", "发表时间",
    "数据库", "被引次数", "下载次数", "详细链接",
]


def ensure_data_dir():
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
        print(f"[信息] 已创建数据目录: {DATA_DIR}")


def build_output_path(keyword, start_page):
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_kw = re.sub(r'[\\/:*?"<>|]', "_", keyword)
    filename = f"{safe_kw}_{ts}_from_page{start_page}.txt"
    return os.path.join(DATA_DIR, filename)


def create_driver():
    options = Options()
    if HEADLESS:
        options.add_argument("--headless=new")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--window-size=1366,768")
    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36 Edg/130.0.0.0"
    )

    try:
        driver = webdriver.Edge(options=options)
    except WebDriverException as e:
        print(f"[错误] 无法启动 Edge 浏览器: {e}")
        print("[提示] 请确认已安装 Microsoft Edge 浏览器")
        sys.exit(1)

    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument",
        {"source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"},
    )

    driver.implicitly_wait(10)
    return driver


def wait_for_verification(driver, timeout=180):
    current_url = driver.current_url
    page_source = driver.page_source
    is_verify = "安全验证" in page_source or "verify" in current_url.lower()

    if is_verify:
        print("\n" + "=" * 50)
        print("  [!!] 检测到知网安全验证页面！")
        print("  请在浏览器窗口中手动完成验证（拖动滑块）")
        print(f"  脚本将自动检测，最多等待 {timeout} 秒 ...")
        print("=" * 50)

    waited = 0
    while waited < timeout:
        try:
            current_url = driver.current_url
            page_source = driver.page_source
        except Exception:
            time.sleep(2)
            waited += 2
            continue

        if "安全验证" not in page_source and "verify" not in current_url.lower():
            if is_verify:
                print("[信息] 验证已通过！继续执行")
            return True

        if waited % 10 == 0 and waited > 0:
            print(f"[信息] 仍在等待验证通过 ... ({waited}/{timeout}s)")

        time.sleep(2)
        waited += 2

    print("[警告] 验证等待超时，尝试继续 ...")
    return False


def do_search(driver, keyword):
    print(f"[信息] 正在打开知网首页 ...")
    driver.get(CNKI_HOME)
    time.sleep(3)

    wait_for_verification(driver)

    print(f"[信息] 正在输入关键词: {keyword}")
    try:
        search_input = WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input#txt_SearchText"))
        )
    except TimeoutException:
        try:
            search_input = driver.find_element(By.CSS_SELECTOR, "input.search-input")
        except NoSuchElementException:
            search_input = driver.find_element(By.CSS_SELECTOR, "input[type='text']")

    search_input.clear()
    search_input.send_keys(keyword)
    time.sleep(1)

    print("[信息] 点击搜索按钮 ...")
    try:
        search_btn = driver.find_element(By.CSS_SELECTOR, "input.search-btn, button.search-btn, input.btn-search")
        search_btn.click()
    except NoSuchElementException:
        try:
            search_btn = driver.find_element(By.CSS_SELECTOR, ".btn-search")
            search_btn.click()
        except NoSuchElementException:
            search_input.send_keys(Keys.RETURN)

    time.sleep(5)

    wait_for_verification(driver)

    print("[信息] 等待搜索结果加载 ...")
    try:
        WebDriverWait(driver, 30).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "table.result-table-list"))
        )
    except TimeoutException:
        try:
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "#gridTable"))
            )
        except TimeoutException:
            print("[警告] 未找到搜索结果表格，可能页面结构变化或搜索无结果")
            print(f"[调试] 当前 URL: {driver.current_url}")
            with open(os.path.join(DATA_DIR, "debug_page.html"), "w", encoding="utf-8") as f:
                f.write(driver.page_source)
            print("[调试] 页面源码已保存到 data/debug_page.html")


def go_to_page(driver, page_num):
    print(f"[信息] 正在跳转到第 {page_num} 页 ...")

    try:
        pager_input = driver.find_element(By.CSS_SELECTOR, "input#txtPageGo")
        pager_input.clear()
        pager_input.send_keys(str(page_num))
        pager_input.send_keys(Keys.RETURN)
        time.sleep(5)
        wait_for_verification(driver)
        return True
    except NoSuchElementException:
        pass

    try:
        page_links = driver.find_elements(By.CSS_SELECTOR, "#PageNext, a.pagesnav, .pagebar a")
        for link in page_links:
            if str(page_num) in link.text.strip():
                link.click()
                time.sleep(5)
                wait_for_verification(driver)
                return True
    except NoSuchElementException:
        pass

    try:
        next_btn = driver.find_element(By.CSS_SELECTOR, "a#PageNext, a.next")
        for _ in range(page_num - 1):
            next_btn.click()
            time.sleep(DELAY)
            wait_for_verification(driver)
            try:
                next_btn = driver.find_element(By.CSS_SELECTOR, "a#PageNext, a.next")
            except NoSuchElementException:
                break
        return True
    except NoSuchElementException:
        pass

    print(f"[警告] 无法跳转到第 {page_num} 页")
    return False


def parse_results(driver, page_source=None):
    if page_source is None:
        page_source = driver.page_source

    soup = BeautifulSoup(page_source, "html.parser")
    articles = []

    rows = soup.select("table.result-table-list tbody tr")
    if not rows:
        grid = soup.select_one("#gridTable")
        if grid:
            rows = grid.select("tr")

    for row in rows:
        article = {}

        title_tag = row.select_one("td.name a.fz14")
        if not title_tag:
            title_tag = row.select_one("td.name a")
        article["标题"] = title_tag.get_text(strip=True) if title_tag else ""
        href = title_tag.get("href", "") if title_tag else ""
        if href and not href.startswith("http"):
            href = "https://kns.cnki.net" + href
        article["详细链接"] = href

        author_tag = row.select_one("td.author")
        article["作者"] = author_tag.get_text(strip=True) if author_tag else ""

        source_tag = row.select_one("td.source")
        article["来源"] = source_tag.get_text(strip=True) if source_tag else ""

        date_tag = row.select_one("td.date")
        article["发表时间"] = date_tag.get_text(strip=True) if date_tag else ""

        db_tag = row.select_one("td.data")
        article["数据库"] = db_tag.get_text(strip=True) if db_tag else ""

        cite_tag = row.select_one("td.cite")
        article["被引次数"] = cite_tag.get_text(strip=True) if cite_tag else "0"

        download_tag = row.select_one("td.download")
        article["下载次数"] = download_tag.get_text(strip=True) if download_tag else "0"

        if article["标题"]:
            articles.append(article)

    return articles


def escape_field(value, delimiter):
    value = str(value).replace('"', '""')
    if delimiter in value or '"' in value or "\n" in value:
        return f'"{value}"'
    return value


def write_header(filepath, fields, delimiter):
    with open(filepath, "a", encoding="utf-8") as f:
        line = delimiter.join(escape_field(field, delimiter) for field in fields)
        f.write(line + "\n")


def write_articles(filepath, articles, fields, delimiter, start_index):
    with open(filepath, "a", encoding="utf-8") as f:
        for i, article in enumerate(articles, start=start_index):
            row_values = [str(i)]
            for field in fields[1:]:
                row_values.append(escape_field(article.get(field, ""), delimiter))
            line = delimiter.join(row_values)
            f.write(line + "\n")
    print(f"[信息] 已写入 {len(articles)} 条记录到文件")


def main():
    print("=" * 60)
    print("  CNKI 知网搜索爬虫 (Selenium + Edge)")
    print("=" * 60)
    print(f"  关键词:   {KEYWORD}")
    print(f"  页码范围: {START_PAGE} - {END_PAGE}")
    print(f"  翻页延迟: {DELAY} 秒")
    print(f"  分隔符:   {repr(DELIMITER)}")
    print(f"  无头模式: {'是' if HEADLESS else '否（显示浏览器窗口）'}")
    print("=" * 60)

    ensure_data_dir()

    output_path = build_output_path(KEYWORD, START_PAGE)
    print(f"[信息] 输出文件: {output_path}")

    write_header(output_path, FIELDS, DELIMITER)

    driver = create_driver()

    try:
        do_search(driver, KEYWORD)

        total_count = 0
        global_seq = (START_PAGE - 1) * 20 + 1

        if START_PAGE > 1:
            go_to_page(driver, START_PAGE)

        for page in range(START_PAGE, END_PAGE + 1):
            print(f"\n[信息] 正在抓取第 {page} 页 ...")

            articles = parse_results(driver)

            if not articles:
                print(f"[警告] 第 {page} 页未解析到结果")
                debug_path = os.path.join(DATA_DIR, f"debug_page{page}.html")
                with open(debug_path, "w", encoding="utf-8") as f:
                    f.write(driver.page_source)
                print(f"[调试] 页面源码已保存到 {debug_path}")

                if page == START_PAGE:
                    print("[提示] 首页未解析到结果，等待 15 秒后重试 ...")
                    for _ in range(15):
                        time.sleep(1)
                        if "安全验证" in driver.page_source:
                            wait_for_verification(driver)
                    articles = parse_results(driver)

                if not articles:
                    print("[信息] 重试后仍无结果，停止爬取")
                    break

            write_articles(output_path, articles, FIELDS, DELIMITER, global_seq)
            total_count += len(articles)
            global_seq += len(articles)

            if page < END_PAGE:
                print(f"[信息] 休息 {DELAY} 秒后翻页 ...")
                time.sleep(DELAY)
                go_to_page(driver, page + 1)

        print("\n" + "=" * 60)
        print(f"  爬取完成！共获取 {total_count} 条记录")
        print(f"  输出文件: {output_path}")
        print(f"  如需继续，可将 START_PAGE 设为 {page + 1} 重新运行")
        print("=" * 60)

    except Exception as e:
        print(f"\n[错误] 爬取过程中发生异常: {e}")
        debug_path = os.path.join(DATA_DIR, "debug_error.html")
        with open(debug_path, "w", encoding="utf-8") as f:
            f.write(driver.page_source)
        print(f"[调试] 错误时页面源码已保存到 {debug_path}")

    finally:
        print("[信息] 正在关闭浏览器 ...")
        try:
            driver.quit()
        except Exception:
            pass


if __name__ == "__main__":
    main()
