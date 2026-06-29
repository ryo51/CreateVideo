import os

# --- 外部API設定 ---
OLLAMA_URL = "http://localhost:11434/api/generate"
LLM_MODEL = "cyberagent-deepseek-14b"
SOVITS_API_URL = "http://127.0.0.1:9872/"

# ComfyUI設定
COMFYUI_URL = "http://127.0.0.1:8188"
# ユーザーの環境に合わせて変更してください
COMFYUI_ROOT = "./ComfyUI" 
COMFYUI_INPUT_DIR = os.path.join(COMFYUI_ROOT, "input")
COMFYUI_OUTPUT_DIR = os.path.join(COMFYUI_ROOT, "output")

# Wikimedia Commons設定
WIKI_USER_AGENT = "XXX/1.0 (your_email@example.com)"
PEXELS_API_KEY = "YOUR_API_KEY_HERE" # 必要な場合は取得したキーを入力

# --- ファイル・パス設定 ---
HISTORY_FILE = "history_log.txt"
FONT_PATH = "./fonts/Corporate-Logo-Bold-ver3.otf" 

if not os.path.exists(FONT_PATH):
    FONT_PATH = "C:/Windows/Fonts/meiryo.ttc" # Windows用フォールバック

TARGET_SIZE = (1080, 1920)

CHANNELS = {
    "local_buzz": {
        "lang": "jp",
        "categories": ["世界の〇〇な動物ランキング"],
        "out_putdir": "output_local_buzz",
        "ref_wav_path": "./assets/voice_sample.wav", # 相対パスに変更
        "ref_text": "サンプルの音声の内容をテキストに起こしてください．",
        "ref_lang": "日文"
    }
}

AVATAR_IDLE_PATH = "./assets/avatar_idle.mp4"
AVATAR_TALK_PATH = "./assets/avatar_talk.mp4"
AVATAR_SIZE = (600, 600)
AVATAR_POS = ("right", "bottom")
LIP_SYNC_THRESHOLD = 0.05