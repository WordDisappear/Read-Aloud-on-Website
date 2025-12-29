import sys
import time
import random
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import NoSuchElementException, TimeoutException, WebDriverException

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

driver = None  # 用於追蹤目前的瀏覽器實例
paused_printed = False


def print_status(msg):
    """印出狀態訊息，並重新顯示 Enter prompt"""
    sys.stdout.write(f"{msg}\n>> ")
    sys.stdout.flush()

def read_article(url, stop_checker, pause_checker):
    global driver, paused_printed
    
    if driver:
        try:
            print_status("偵測到舊的瀏覽器，正在關閉中...")
            driver.quit()
        except Exception as e:
            print_status("關閉舊瀏覽器時出錯：" + str(e))
        finally:
            driver = None
            time.sleep(1)

    try:
        # options = webdriver.ChromeOptions()
        options = Options()
        options.add_argument("--headless")
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-gpu')
        options.add_argument("--window-size=1920,1080")
        options.add_argument("--autoplay-policy=no-user-gesture-required")
        options.add_argument(
            "user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36"
        )

        driver = webdriver.Chrome(options=options)
        driver.execute_cdp_cmd("Emulation.setScriptExecutionDisabled", {"value": True})

        driver.get(url)
    except WebDriverException as e:
        print_status("無法開啟瀏覽器或 URL 錯誤：" + str(e))
        return "Invalid URL. Please enter a correct Medium article URL."

    file = "result.txt"
    title_text = ""

    try:
        # 抓標題
        try:
            title = WebDriverWait(driver, 5).until(
                EC.presence_of_element_located((By.CLASS_NAME, "pw-post-title"))
            )
            title_text = title.text.strip()
            print_status("成功找到標題：" + title_text)
        except TimeoutException:
            print_status("等太久仍找不到標題")
            return "Cannot find article title. Please check the URL."
        
        # 抓文章本體（Class name: pw-post-body-paragraph）
        try:
            article = WebDriverWait(driver, 5).until(
                EC.presence_of_all_elements_located((By.CLASS_NAME, "pw-post-body-paragraph"))
            )
        except TimeoutException:
            print_status("等太久仍找不到文章內容區塊（pw-post-body-paragraph）")
            return "Cannot find article content. Please check the URL."
        # 把標題 + 文章內容寫進檔案
        with open(file, "w", encoding="utf-8") as f:
            # 先寫標題
            if title_text:
                f.write(title_text + "\n\n")

            # 再寫文章段落（p 標籤）
            for line in article:
                text = line.text.strip()
                if text:
                    f.write(text + "\n")

        with open(file, "r", encoding="utf-8") as f:
            content = f.read()

        paragraphs = content.split("\n")
        driver.set_script_timeout(300)
        driver.execute_cdp_cmd("Emulation.setScriptExecutionDisabled", {"value": False})

        for p in paragraphs:
            if p.strip() == "":
                continue

            if stop_checker():
                print_status("偵測到停止命令，中止播放")
                break

            sentences = p.split(".")
            for sentence in sentences:
                if stop_checker():
                    print_status("偵測到停止命令，中止播放")
                    break

                # --- pause 檢查 ---
                while pause_checker():
                    if not paused_printed:
                        paused_printed = True
                        print_status("暫停中...")
                    time.sleep(0.5)
                # 恢復播放時重置
                paused_printed = False
                # ------------------

                sentence = sentence.strip()
                if sentence == "":
                    continue
                text_to_speak = sentence + "."

                driver.execute_async_script("""
                    var text = arguments[0];
                    var done = arguments[arguments.length - 1];
                    var u = new SpeechSynthesisUtterance(text);
                    u.lang = 'en-US';
                    u.rate = 0.9;
                    u.pitch = 1;
                    u.volume = 1;
                    u.onend = () => done();
                    speechSynthesis.speak(u);
                """, text_to_speak)

                time.sleep(0.5)

            if stop_checker():
                break
            time.sleep(1)

        print_status("播放完畢！")
        return None

    finally:
        if driver:
            try:
                driver.quit()
                print_status("已關閉瀏覽器。")
            except Exception as e:
                print_status("關閉瀏覽器失敗：" + str(e))
            driver = None
