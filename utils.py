import os
import shutil
import imageio_ffmpeg
import config_youtube as config
import glob

def setup_ffmpeg():
    """FFmpegのパスを通す"""
    try:
        src_ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        cwd = os.getcwd()
        dst_ffmpeg = os.path.join(cwd, "ffmpeg.exe")
        if not os.path.exists(dst_ffmpeg):
            shutil.copy(src_ffmpeg, dst_ffmpeg)
        if cwd not in os.environ["PATH"]:
            os.environ["PATH"] = cwd + os.pathsep + os.environ["PATH"]
    except Exception:
        pass

def load_history():
    """履歴ファイルの読み込み"""
    if not os.path.exists(config.HISTORY_FILE): return []
    with open(config.HISTORY_FILE, "r", encoding="utf-8") as f:
        return [line.strip() for line in f.readlines()]

def save_history(data):
    """生成した動画の情報を履歴に保存"""
    with open(config.HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(data["title"] + "\n")
        if "items" in data:
            for item in data["items"]:
                f.write(item["name"] + "\n")

def save_metadata_to_file(data, filename, output_dir):
    filepath = os.path.join(output_dir, filename)
    script = []
    visuals_query = []
    # イントロ部分があれば追加
    if "intro_hook" in data:
        script.append("【Intro】")
        script.append(data["intro_hook"])
        
    # ランキング部分
    if "items" in data:
        for item in data["items"]: 
            script.append(f"Rank {item['rank']}: {item['name']}")
            script.append(item["script"])
            visuals_query.append(f"Rank {item['rank']}: {item['name']}")
            visuals_query.append(item["visual_query"])
    content = f"""
==================================================
【動画タイトル】
{data.get('title', 'No Title')}
==================================================
【台本】
{script}
==================================================
【画像生成クエリ】
{visuals_query}
==================================================
    """
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content.strip())
    print(f"📄 メタデータを保存しました: {filepath}")

# --- ★新規追加: 中間ファイルお掃除関数 ---
# --- ★新規追加: 起動時一括お掃除関数 ---
def perform_initial_cleanup(target_dirs):
    """
    プログラム開始時に実行。指定フォルダ内の中間ファイルを全て削除する。
    ただし、完成した動画（VIRAL_RANKING_...）と重要ファイルは残す。
    """
    print("🧹 [初期化] フォルダの掃除を開始します...")
    
    # 削除対象の拡張子
    extensions = ["*.mp4", "*.mp3", "*.wav", "*.txt", "*.json", "*.png", "*.jpg"]
    # 削除してはいけないファイル（完全一致または前方一致用）
    ignore_prefixes = ["VIRAL_RANKING_", "history_log", "ffmpeg"]
    
    total_deleted = 0
    
    for folder in target_dirs:
        if not os.path.exists(folder):
            continue
            
        print(f"   📂 チェック中: {folder}")
        for ext in extensions:
            # フォルダ内の全ファイルを検索
            search_path = os.path.join(folder, ext)
            files = glob.glob(search_path)
            
            for file_path in files:
                filename = os.path.basename(file_path)
                
                # ガード処理: 最終成果物ならスキップ
                is_safe = False
                for prefix in ignore_prefixes:
                    if filename.startswith(prefix):
                        is_safe = True
                        break
                
                if is_safe:
                    continue
                
                # 削除実行
                try:
                    os.remove(file_path)
                    total_deleted += 1
                except Exception as e:
                    print(f"   ⚠️ 削除エラー: {filename} ({e})")

    if total_deleted > 0:
        print(f"   ✨ スッキリ！合計 {total_deleted} 個の不要ファイルを削除しました。\n")
    else:
        print("   ✅ 削除対象はありませんでした。\n")