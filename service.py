import os
import json
import requests
import shutil
import random
import time
import urllib.request
import config_youtube as config
import utils__youtube as utils__youtube

# So-VITS用クライアント
try:
    from gradio_client import Client, handle_file as file_wrapper
except ImportError:
    try:
        from gradio_client import Client, file as file_wrapper
    except ImportError:
        print("⚠️ gradio_client not found. pip install gradio_client")
        file_wrapper = None

# --- VRAM管理用 ---
def unload_ollama():
    """Ollamaのモデルをメモリから解放する"""
    try:
        # keep_alive: 0 を送ると即座にアンロードされます
        payload = {"model": config.LLM_MODEL, "keep_alive": 0}
        requests.post(f"{config.OLLAMA_URL.replace('/api/generate', '/api/chat')}", json=payload) 
        # generateエンドポイントでも効く場合がありますが、chatの方が確実な場合も。
        # 念のためgenerateにも空リクエストを送る
        requests.post(config.OLLAMA_URL, json={"model": config.LLM_MODEL, "prompt": "", "keep_alive": 0})
        print("📉 Ollama VRAM released.")
    except Exception as e:
        print(f"⚠️ Ollama unload failed: {e}")

# --- LLM (Ollama) ---
def generate_script_local(channel_config):
    history = utils__youtube.load_history()
    current_category = random.choice(channel_config["categories"])
    print(f"🧠 Ollama ({config.LLM_MODEL}): '{current_category}' で台本構想中...")
    
    prompt = f"""
    あなたはYouTubeショート動画専門のプロ脚本家（日本人）です。
    以下のテーマに関するランキング動画の台本をJSON形式で作成してください。
    テーマ: 「{current_category}」
    【厳守ルール】
    1. **完全日本語**: 出力は自然な日本語のみを使用すること。
    2. **文字数遵守**: 各項目の台本(script)は、必ず**「80文字〜100文字」**で記述すること。
    3. **ネタバレ回避**: 画面上のキーワード(keyword)に答えを書かず、興味を引く言葉にする。
    4. **重複回避**: 以下のトピックは使用しない: {history[-10:]}
    5. **CTA**: 動画の最後に必ず「みんなはどの動物が一番〇〇だと思った？ぜひコメントで教えてね」という趣旨のセリフを入れる。
    【出力フォーマット（JSONのみ出力）】
    {{
        "title": "世界の〇〇な動物TOP3 (日本語)",
        "intro_hook": "冒頭のフック (日本語, 30文字程度)",
        "intro_visual": "Visual search query (English)",
        "intro_keyword": "冒頭キーワード (日本語, 6文字以内)",
        "items": [
            {{
                "rank": 3,
                "name": "項目名 (日本語)",
                "script": "台本 (日本語, 3〜4文で具体的に解説。約100文字必須)",
                "keyword": "衝撃ワード (日本語, 6文字以内)",
                "visual_query": "項目名の英語訳 (English)"
            }},
            {{
                "rank": 2,
                "name": "項目名 (日本語)",
                "script": "台本 (日本語, 3〜4文で具体的に解説。約100文字必須)",
                "keyword": "項目名と一致させる",
                "visual_query": "項目名の英語訳 (English)"
            }},
            {{
                "rank": 1,
                "name": "項目名 (日本語)",
                "script": "台本 (日本語, 3〜4文で具体的に解説。約100文字必須)",
                "keyword": "項目名と一致させる",
                "visual_query": "項目名の英語訳 (English)"
            }}
        ],
        "outro_text": "締めの言葉 (日本語)",
        "outro_visual": "Visual search query (English)"}}
    """    
    payload = {
        "model": config.LLM_MODEL,
        "prompt": prompt,
        "format": "json", 
        "stream": False,
        "options": {"temperature": 0.9}
    }
    try:
        response = requests.post(config.OLLAMA_URL, json=payload)
        response.raise_for_status()
        raw_text = response.json()["response"].strip()
        
        # 不要なMarkdown記法の削除
        if raw_text.startswith("```json"): raw_text = raw_text[7:]
        if raw_text.endswith("```"): raw_text = raw_text[:-3]
        
        data = json.loads(raw_text)
        
        # ★ここでVRAM解放
        unload_ollama()
        
        return data
    except Exception as e:
        print(f"❌ Ollama Error: {e}")
        return None

# --- Audio (So-VITS) ---
def generate_audio_sovits(text, channel_conf, filename, output_dir):
    output_path = os.path.join(output_dir, filename)
    ref_wav_full_path = os.path.abspath(channel_conf["ref_wav_path"])
    
    if not os.path.exists(ref_wav_full_path):
        print(f"⚠️ 参照音声なし: {ref_wav_full_path}")
        return None

    try:
        client = Client(config.SOVITS_API_URL)
        result = client.predict(
            ref_wav_path=file_wrapper(ref_wav_full_path),
            prompt_text=channel_conf["ref_text"],
            prompt_language=channel_conf["ref_lang"],
            text=text,
            text_language="日文",
            how_to_cut="凑四句一切",
            top_k=15, top_p=1, temperature=1, ref_free=False, speed=1, if_freeze=False, inp_refs=None, sample_steps=32, if_sr=False, pause_second=0.3,
            api_name="/get_tts_wav"
        )
        final_path = result[0] if isinstance(result, tuple) else result
        if final_path and isinstance(final_path, str) and os.path.exists(final_path):
            if os.path.exists(output_path): os.remove(output_path)
            shutil.move(final_path, output_path)
            return output_path
        return None
    except Exception as e:
        print(f"❌ So-VITS Error: {e}")
        return None

# --- Visual (Wiki & ComfyUI) ---

def search_wikimedia_image(query, filename, output_dir):
    print(f"🔍 Wiki検索: {query}")
    endpoint = "https://commons.wikimedia.org/w/api.php"
    params = {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": f"{query} filetype:bitmap", "gsrnamespace": 6, "gsrlimit": 5,
        "prop": "imageinfo", "iiprop": "url|mime",
    }
    headers = {"User-Agent": config.WIKI_USER_AGENT}

    try:
        r = requests.get(endpoint, params=params, headers=headers)
        data = r.json()
        pages = data.get("query", {}).get("pages", {})
        if not pages:
            print(f"   ⚠️ 画像なし: {query}")
            return None
        
        page_id = random.choice(list(pages.keys()))
        image_info = pages[page_id]["imageinfo"][0]
        image_url = image_info["url"]
        
        ext = image_url.split(".")[-1]
        local_path = os.path.join(output_dir, f"{filename}.{ext}")
        
        urllib.request.urlretrieve(image_url, local_path)
        return local_path
    except Exception as e:
        print(f"   ❌ Wiki Error: {e}")
        return None

def generate_video_comfyui(image_path, filename_prefix, output_dir):
    print(f"🎨 ComfyUI動画生成: {filename_prefix}")
    
    if not os.path.exists(config.COMFYUI_INPUT_DIR):
        print(f"   ❌ ComfyUI input dir error")
        return None
        
    input_image_name = f"novise_temp_{int(time.time())}.jpg"
    comfy_input_path = os.path.join(config.COMFYUI_INPUT_DIR, input_image_name)
    shutil.copy(image_path, comfy_input_path)
    
    # SVD Workflow (環境に合わせてNode IDを確認してください)
    prompt_workflow = {
        "3": { "inputs": { "seed": random.randint(1, 9999999999), "steps": 20, "cfg": 2.5, "sampler_name": "euler", "scheduler": "karras", "denoise": 1, "model": ["14", 0], "positive": ["12", 0], "negative": ["12", 1], "latent_image": ["12", 2] }, "class_type": "KSampler" },
        "8": { "inputs": { "samples": ["3", 0], "vae": ["15", 2] }, "class_type": "VAEDecode" },
        "12": { "inputs": { "width": 1024, "height": 576, "video_frames": 14, "motion_bucket_id": 200, "fps": 6, "augmentation_level": 0.1, "clip_vision": ["15", 1], "init_image": ["24", 0], "vae": ["15", 2] }, "class_type": "SVD_img2vid_Conditioning" },
        "14": { "inputs": { "min_cfg": 1, "model": ["15", 0] }, "class_type": "VideoLinearCFGGuidance" },
        "15": { "inputs": { "ckpt_name": "svd.safetensors" }, "class_type": "ImageOnlyCheckpointLoader" },
        "23": { "inputs": { "image": input_image_name }, "class_type": "LoadImage" },
        "24": { "inputs": { "target_width": 1024, "target_height": 576, "padding_color": "white", "interpolation": "lanczos", "image": ["23", 0] }, "class_type": "ResizeAndPadImage" },
        "28": { "inputs": { "frame_rate": 10, "loop_count": 0, "filename_prefix": filename_prefix, "format": "video/h264-mp4", "save_output": True, "images": ["8", 0] }, "class_type": "VHS_VideoCombine" }
    }

    try:
        p = {"prompt": prompt_workflow}
        data = json.dumps(p).encode('utf-8')
        req = urllib.request.Request(f"{config.COMFYUI_URL}/prompt", data=data)
        with urllib.request.urlopen(req) as res:
            response = json.loads(res.read())
            prompt_id = response['prompt_id']
            print(f"   ⏳ キュー送信完了 ID: {prompt_id}")

        # ポーリング (タイムアウト付き)
        time.sleep(5)
        start_time = time.time()
        TIMEOUT = 300 # 5分
        
        while True:
            if time.time() - start_time > TIMEOUT:
                print("   ⏰ ComfyUI Timed out.")
                return None
                
            history_url = f"{config.COMFYUI_URL}/history/{prompt_id}"
            try:
                with urllib.request.urlopen(history_url) as res:
                    history = json.loads(res.read())
            except:
                time.sleep(3)
                continue
                
            if prompt_id in history:
                outputs = history[prompt_id]['outputs']
                if '28' in outputs and 'gifs' in outputs['28']:
                    generated_filename = outputs['28']['gifs'][0]['filename']
                    src_path = os.path.join(config.COMFYUI_OUTPUT_DIR, generated_filename)
                    dst_path = os.path.join(output_dir, f"{filename_prefix}.mp4")
                    time.sleep(1)
                    shutil.copy(src_path, dst_path)
                    print(f"   ✅ ComfyUI完了: {dst_path}")
                    return dst_path
                else:
                    print("   ⚠️ 出力が見つかりません (Node ID 28?)")
                    return None
            
            print(".", end="", flush=True)
            time.sleep(3)

    except Exception as e:
        print(f"   ❌ ComfyUI Error: {e}")
        return None

def generate_background_video(query, filename_base, output_dir):
    img_path = search_wikimedia_image(query, filename_base, output_dir)
    if not img_path: return None
    return generate_video_comfyui(img_path, filename_base, output_dir)