from urllib.parse import quote
import atexit
import sys
import threading
from playwright.sync_api import Error as PlaywrightError, sync_playwright

HEADLESS = True
BLOCK_RESOURCES = {"stylesheet", "media"}

_playwright = None
_browser = None

# 🌟 核心修复 1：加一把全局线程锁，强制排队执行
_sfw_lock = threading.Lock()

def _launch(p, headless):
    try:
        return p.chromium.launch(headless=headless)
    except PlaywrightError:
        return p.chromium.launch(channel="msedge", headless=headless)

def _block_heavy(route):
    if route.request.resource_type in BLOCK_RESOURCES:
        route.abort()
    else:
        route.continue_()

def _new_page():
    global _playwright, _browser
    if _browser is None or not _browser.is_connected():
        if _playwright is None:
            _playwright = sync_playwright().start()
        _browser = _launch(_playwright, HEADLESS)
    page = _browser.new_page()
    page.route("**/*", _block_heavy)
    return page

def shutdown():
    global _playwright, _browser
    if _browser is not None:
        _browser.close()
        _browser = None
    if _playwright is not None:
        _playwright.stop()
        _playwright = None

atexit.register(shutdown)

def _goto(page, url, attempts=3, timeout=45000):
    last_err = None
    for i in range(attempts):
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            return
        except PlaywrightError as e:
            last_err = e
            # 🌟 核心修复 2：绝对不能用 print！改成 sys.stderr.write
            sys.stderr.write(f"打开 {url} 失败（第 {i + 1}/{attempts} 次）：{str(e).splitlines()[0]}\n")
            if "ERR_CONNECTION_TIMED_OUT" not in str(e) and "ERR_CONNECTION_CLOSED" not in str(e):
                raise
            page.wait_for_timeout(3000 * (i + 1))
    raise last_err

def get_songs(rows):
    songs = []
    for row in rows:
        tds = row.locator("td")
        if tds.count() >= 3:
            rank = tds.nth(0).inner_text().strip()
            a_tag = tds.nth(1).locator("a")
            song_name = a_tag.inner_text().strip()
            song_url = "https://www.gequhai.com" + a_tag.get_attribute("href")
            singer = tds.nth(2).inner_text().strip()
            songs.append({"排名": rank, "歌名": song_name, "歌手": singer, "链接": song_url})
    sys.stderr.write("get_songs没问题")
    return songs

def songs(search_str):
    # 🌟 核心修复 3：把整个操作包在锁里，别让多线程打架
    with _sfw_lock:
        url = "https://www.gequhai.com/search?s=" + quote(search_str)
        page = _new_page()
        try:
            _goto(page, url)
            try:
                page.wait_for_selector("#myTables tbody tr", timeout=3000)
            except PlaywrightError:
                sys.stderr.write(f"没有搜到「{search_str}」的结果\n")
                return []
            sys.stderr.write(f"songs没问题")
            return get_songs(page.locator("#myTables tbody tr").all())
        finally:
            page.close()

def player(song_url):
    # 🌟 核心修复 4：加锁
    with _sfw_lock:
        page = _new_page()
        try:
            _goto(page, song_url)
            page.wait_for_selector("#aplayer")
            lrc = page.locator("#content-lrc2").inner_text()
            page.locator(".aplayer-pic").click()
            try:
                page.wait_for_function("() => window.mp3_url", timeout=10000)
            except PlaywrightError:
                sys.stderr.write("警告：等待 mp3_url 超时\n")
            return lrc, page.evaluate("() => window.mp3_url")
        finally:
            page.close()