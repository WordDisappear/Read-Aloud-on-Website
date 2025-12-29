from flask import Flask, render_template, request
import threading
import time
import requests
import Medium_test
import Vocus

app = Flask(__name__)

player = {
    "is_playing": False,
    "paused": False,
    "status": "Waiting for URL input",
    "current_url": None,
}

current_thread = None
stop_flag = False

# --------------------------------
# 支援的網站設定（可以自己加）
# --------------------------------
SUPPORTED_SITES = {
    "medium": {
        "domains": [
            "https://medium.com/",
        ],
        "reader": Medium_test,
        "name": "Medium",
    },
    "vocus": {
        "domains": [
            "https://www.vocus.com.au/",
        ],
        "reader": Vocus,
        "name": "Vocus",
    },
}


def detect_site(url: str):
    """
    根據 URL 判斷是哪一個網站，回傳 (site_key, site_config)
    ex: ("medium", SUPPORTED_SITES["medium"])
        ("vocus", SUPPORTED_SITES["vocus"])
        (None, None) -> 不支援的網站
    """
    for key, conf in SUPPORTED_SITES.items():
        for d in conf["domains"]:
            if url.startswith(d):
                return key, conf
    return None, None


# --------------------------------
# 背景執行的朗讀函式
# --------------------------------
def run_reader(url):
    global stop_flag, player

    # 先判斷是哪個網站
    site_key, site_conf = detect_site(url)
    if site_key is None:
        player["status"] = "Unsupported URL. Only Medium and Vocus are supported currently."
        player["is_playing"] = False
        player["paused"] = False
        stop_flag = False
        return

    reader_module = site_conf["reader"]
    site_name = site_conf["name"]

    player["is_playing"] = True
    player["paused"] = False
    player["status"] = f"Playing ({site_name}): {url}"
    player["current_url"] = url

    # 播放前先取消舊的語音（避免 async 語音沒中斷）
    if getattr(reader_module, "driver", None):
        try:
            reader_module.driver.execute_script("speechSynthesis.cancel();")
        except Exception:
            pass

    
    # 呼叫對應網站的 read_article()
    error_message = reader_module.read_article(
        url,
        lambda: stop_flag,          # stop_checker
        lambda: player["paused"]    # pause_checker
    )

    if error_message is not None:
        player["status"] = error_message
    else:
        player["status"] = "Playback finished!"

    player["is_playing"] = False
    player["paused"] = False
    stop_flag = False


# --------------------------------
# Web UI routes
# --------------------------------
@app.route('/')
def index():
    return render_template("index.html", status=player["status"])


# --------------------------------
# CLI: start / pause / resume / stop
# --------------------------------
@app.route('/read', methods=['POST'])
def read_url():
    global current_thread, stop_flag, player

    # 可能從 form 或 json 來
    url = request.form.get("url") if request.form.get("url") else (
        request.json.get("url") if request.is_json else None
    )
    if not url:
        player["status"] = "No URL provided."
        return render_template('index.html', status=player["status"])

    url = url.strip()

    # URL 格式檢查：Medium 或 Vocus
    site_key, site_conf = detect_site(url)
    if site_key is None:
        player["status"] = "Invalid URL. Please enter a Medium or Vocus article URL."
        return render_template('index.html', status=player["status"])

    # HTTP 檢查
    # try:
    #     r = requests.head(url, allow_redirects=True, timeout=3)
    #     if r.status_code != 200:
    #         player["status"] = f"Cannot access URL: HTTP {r.status_code}"
    #         return render_template('index.html', status=player["status"])
    # except requests.RequestException:
    #     player["status"] = "Cannot access URL. Please check the URL."
    #     return render_template('index.html', status=player["status"])

    # 停止舊播放
    if player["is_playing"]:
        stop_flag = True
        if current_thread:
            current_thread.join()  # 等舊播放 thread 完全退出

    # 播放新文章
    stop_flag = False
    player["paused"] = False

    current_thread = threading.Thread(target=run_reader, args=(url,))
    current_thread.start()

    player["status"] = f"Playing ({site_conf['name']}): {url}"
    return render_template('index.html', status=player["status"])


@app.route('/pause', methods=['POST'])
def pause_reading():
    global player
    if player["is_playing"]:
        player["paused"] = True
        player["status"] = "Playback paused"
    return render_template('index.html', status=player["status"])


@app.route('/resume', methods=['POST'])
def resume_reading():
    global player
    if player["is_playing"]:
        player["paused"] = False
        player["status"] = f"Playing: {player['current_url']}"
    return render_template('index.html', status=player["status"])


@app.route('/stop', methods=['POST'])
def stop_reading():
    global stop_flag, player
    stop_flag = True

    # 兩個 reader 都試著 cancel 一下（避免哪邊有 driver）
    for module in (Medium_test, Vocus):
        if getattr(module, "driver", None):
            try:
                module.driver.execute_script("speechSynthesis.cancel();")
            except Exception:
                pass

    player["is_playing"] = False
    player["paused"] = False
    player["status"] = "Playback stopped"

    return render_template('index.html', status=player["status"])


# --------------------------------
# UI: start / stop（給前端 JS toggle 用）
# --------------------------------
@app.route('/toggle', methods=['POST'])
def toggle_play():
    global stop_flag, player, current_thread

    url = request.form.get("url", "").strip()

    # -------------------------------
    # 輸入新 URL → 切換文章
    # -------------------------------
    if url and url != (player["current_url"] or ""):
        # URL 格式檢查：Medium 或 Vocus
        site_key, site_conf = detect_site(url)
        if site_key is None:
            player["status"] = "Invalid URL. Enter a Medium or Vocus article URL."
            return {"status": player["status"]}

        # HTTP 可存取檢查
        # try:
        #     r = requests.head(url, allow_redirects=True, timeout=3)
        #     if r.status_code != 200:
        #         player["status"] = f"Cannot access URL: HTTP {r.status_code}"
        #         return {"status": player["status"]}
        # except Exception:
        #     player["status"] = "Cannot access URL"
        #     return {"status": player["status"]}

        # 停掉舊播放（安全做法）
        if player["is_playing"]:
            stop_flag = True
            if current_thread:
                current_thread.join()

        stop_flag = False
        player["paused"] = False

        current_thread = threading.Thread(target=run_reader, args=(url,))
        current_thread.start()

        player["status"] = f"Playing ({site_conf['name']}): {url}"
        player["current_url"] = url
        return {"status": player["status"]}

    # -------------------------------
    # 沒輸入新 URL → toggle pause / resume
    # -------------------------------
    # 狀態 1：沒在播放 → 什麼也不做
    if not player["is_playing"]:
        player["status"] = "No article is playing"
        return {"status": player["status"]}

    # 狀態 2：正在播放 且 paused = False → pause
    if player["is_playing"] and not player["paused"]:
        player["paused"] = True
        player["status"] = "Pausing..."
        return {"status": player["status"]}

    # 狀態 3：正在播放 且 paused = True → resume
    if player["is_playing"] and player["paused"]:
        player["paused"] = False
        player["status"] = "Resuming..."
        return {"status": player["status"]}

    return {"status": player["status"]}


@app.route('/status')
def get_status():
    return {"status": player["status"],
            "is_playing": player["is_playing"],
            "paused": player["paused"]
    }


if __name__ == '__main__':
    app.run(debug=True, port=5000)
