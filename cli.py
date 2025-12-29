import os
import webbrowser
from multiprocessing import Process
import requests
import logging
import time
from app import app  # 引入你的 Flask app

BASE_URL = "http://127.0.0.1:5000"

# ----------------------------
# 啟動 Flask server 背景執行
# ----------------------------
def run_flask():
    log = logging.getLogger('werkzeug')
    log.setLevel(logging.ERROR)  # 關閉 Flask 日誌輸出
    app.run(port=5000, debug=False, use_reloader=False)


def open_browser():
    time.sleep(1)  # 等 Flask server 真正啟動
    try:
        # Windows
        if os.name == "nt":
            os.startfile(BASE_URL)
        else:
            webbrowser.open(BASE_URL)
    except Exception as e:
        print("Failed to open browser:", str(e))

# ----------------------------
# CLI 控制 loop
# ----------------------------
def send_command(command, url=None):
    try:
        if command == "start":
            if not url:
                print("Error: Please provide a URL to start.")
                return
            # URL 格式檢查
            if not (url.startswith("https://medium.com/") or url.startswith("https://www.vocus.com.au/")):
                print("Unsupported URL. Only Medium and Vocus are supported currently.")
                return

            # HTTP 可存取檢查
            # try:
            #     r = requests.head(url, allow_redirects=True, timeout=3)
            #     if r.status_code != 200:
            #         print(f"Cannot access URL: HTTP {r.status_code}")
            #         return
            # except requests.RequestException:
            #     print("Cannot access URL. Please check the URL.")
            #     return
            data = {"url": url}
            requests.post(f"{BASE_URL}/read", data=data)
            print("Start command sent.")
        elif command == "pause":
            requests.post(f"{BASE_URL}/pause")
            print("Pause command sent.")
        elif command == "resume":
            requests.post(f"{BASE_URL}/resume")
            print("Resume command sent.")
        elif command == "stop":
            requests.post(f"{BASE_URL}/stop")
            print("Stop command sent.")
        else:
            print("Unknown command. Use: start <url>, pause, resume, stop")
    except requests.exceptions.RequestException as e:
        print("Error connecting to Flask server:", str(e))

if __name__ == "__main__":
    # 啟動 Flask server 在另一個 process
    flask_process = Process(target=run_flask, daemon=True)
    flask_process.start()

    # 開瀏覽器（GUI）
    open_browser()

    # 等 Flask server 啟動
    time.sleep(1)
    print("Flask server started in background...")

    
    print("CLI Controller for Medium Webpage TTS")
    print("Commands: start <url>, pause, resume, stop, exit")


    current_url = None
    while True:
        cmd = input(">> ").strip()
        if cmd == "exit":
            print("Exiting CLI.")
            break
        elif cmd.startswith("start "):
            _, url = cmd.split(" ", 1)
            current_url = url
            send_command("start", url)
        elif cmd in ["pause", "resume", "stop"]:
            send_command(cmd)
        else:
            print("Invalid command.")
