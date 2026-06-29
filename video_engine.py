import os
import numpy as np
import config_youtube as config
import services__youtube as services
from moviepy import VideoFileClip, AudioFileClip, TextClip, CompositeVideoClip, concatenate_videoclips, VideoClip, vfx
from moviepy.video.fx import Loop, Resize, Crop

# --- ★アバター動画生成 (軽量化・高速版) ---
class AvatarVideoAnimator:
    def __init__(self, idle_path, talk_path):
        # Audioなしでロード (メモリ節約)
        self.clip_idle = VideoFileClip(idle_path).without_audio()
        self.clip_talk = VideoFileClip(talk_path).without_audio()
        
        # エフェクトを事前適用 (レンダリング時の計算削減)
        # クロマキー + リサイズ + ループ
        self.clip_idle = self._apply_pre_effects(self.clip_idle)
        self.clip_talk = self._apply_pre_effects(self.clip_talk)

    def _apply_pre_effects(self, clip):
        # 緑色透過、サイズ変更を最初にやっておく
        clip = clip.with_effects([
            vfx.MaskColor(color=[0, 255, 0], threshold=30, stiffness=5),
            Resize(width=config.AVATAR_SIZE[0]),
            Loop(duration=1000)
        ])
        return clip

    def generate_lip_sync_clip(self, audio_clip):
        """音声に合わせて Idle/Talk を切り替え (事前計算方式)"""
        duration = audio_clip.duration
        fps = 30 # 動画のFPSに合わせる
        
        # --- 1. 音声解析を一括実行 (計算量 O(1)化) ---
        audio_array = audio_clip.to_soundarray(fps=fps)
        if audio_array.ndim > 1:
            audio_array = audio_array.mean(axis=1) # モノラル化
            
        # RMS計算と閾値判定をベクトル演算で行う
        # abs値が閾値を超えているフレームはTrue
        is_talking_array = np.abs(audio_array) > config.LIP_SYNC_THRESHOLD
        
        # 配列長さを確保
        n_frames = len(is_talking_array)

        # --- 2. フレーム生成関数 ---
        def make_frame(t):
            idx = int(t * fps)
            if idx >= n_frames: idx = n_frames - 1
            
            # 配列参照のみ (高速)
            is_talking = is_talking_array[idx]
            
            target_clip = self.clip_talk if is_talking else self.clip_idle
            return target_clip.get_frame(t % target_clip.duration)

        # --- 3. マスク生成関数 ---
        def make_mask(t):
            idx = int(t * fps)
            if idx >= n_frames: idx = n_frames - 1
            
            is_talking = is_talking_array[idx]
            target_clip = self.clip_talk if is_talking else self.clip_idle
            
            if target_clip.mask:
                return target_clip.mask.get_frame(t % target_clip.duration)
            return 1.0

        video = VideoClip(make_frame, duration=duration)
        mask = VideoClip(make_mask, duration=duration)
        mask.is_mask = True
        video = video.with_mask(mask)
        
        # 位置指定
        video = video.with_position(config.AVATAR_POS)
        
        return video

# --- ヘルパー関数群 (既存と同様だが最適化) ---
def create_keyword_clip(keyword, duration):
    safe_text = keyword + "\n "
    return TextClip(
        text=safe_text, font=config.FONT_PATH, **config.KEYWORD_SETTINGS
    ).with_position('center').with_duration(duration)

def create_rank_badge(rank, duration):
    text = f"👑 {rank}" if rank == 1 else f"No.{rank}"
    color = "gold" if rank == 1 else "white"
    return TextClip(
        text=text, font=config.FONT_PATH, font_size=80, color=color, 
        stroke_color="black", stroke_width=4
    ).with_position((30, 150)).with_duration(duration)

def create_title_clip(title, duration):
    return TextClip(
        text=title, font=config.FONT_PATH, **config.TITLE_SETTINGS
    ).with_position(('center', 50)).with_duration(duration)

def _process_bg_video(path, duration):
    clip = VideoFileClip(path)
    target_w, target_h = config.TARGET_SIZE
    # アスペクト比維持切り出し (Center Crop)
    return clip.with_effects([
        Resize(height=target_h),
        Crop(width=target_w, height=target_h, x_center=target_w/2, y_center=target_h/2),
        Loop(duration=duration)
    ])

def _create_safe_clip(bg_path, voice_path, script_item, script_data, is_intro=False):
    try:
        if not bg_path or not voice_path: return None
        if not os.path.exists(bg_path) or not os.path.exists(voice_path): return None

        audio_clip = AudioFileClip(voice_path)
        duration = audio_clip.duration
        
        # 背景動画処理
        bg_clip = _process_bg_video(bg_path, duration)
        
        # アバター合成
        avatar_clip = None
        if os.path.exists(config.AVATAR_IDLE_PATH):
            animator = AvatarVideoAnimator(config.AVATAR_IDLE_PATH, config.AVATAR_TALK_PATH)
            avatar_clip = animator.generate_lip_sync_clip(audio_clip)

        video_clip = bg_clip.with_audio(audio_clip)

        clips_to_composite = [video_clip]
        
        if "title" in script_data:
            clips_to_composite.append(create_title_clip(script_data["title"], duration))

        if avatar_clip:
            clips_to_composite.append(avatar_clip)

        if is_intro:
            if "intro_keyword" in script_data:
                clips_to_composite.append(create_keyword_clip(script_data["intro_keyword"], duration))
        else:
            if "keyword" in script_item:
                clips_to_composite.append(create_keyword_clip(script_item.get("keyword", script_item["name"]), duration))
            if "rank" in script_item:
                clips_to_composite.append(create_rank_badge(script_item["rank"], duration))

        return CompositeVideoClip(clips_to_composite, size=config.TARGET_SIZE).with_duration(duration)

    except Exception as e:
        print(f"   ❌ クリップ作成エラー: {e}")
        return None

# --- ★バッチ処理型アセンブル関数 (VRAM最適化) ---
async def assemble_viral_video(script_data, channel_conf, output_dir, timestamp):
    print("🎬 動画アセット生成プロセス開始（VRAM最適化モード）...")
    
    items = script_data["items"]
    items.sort(key=lambda x: x['rank'], reverse=True)
    
    # アセットパス格納用辞書
    assets = {
        "intro": {"bg": None, "voice": None},
        "items": {} 
    }
    for item in items:
        assets["items"][item["rank"]] = {"bg": None, "voice": None}

    # ==========================================
    # Phase 1: 音声一括生成 (So-VITS)
    # 軽い処理を先に済ませる
    # ==========================================
    print("\n🎙️ [Phase 1] 音声一括生成中...")
    
    assets["intro"]["voice"] = services.generate_audio_sovits(
        script_data["intro_hook"], channel_conf, f"intro_voice_{timestamp}.wav", output_dir
    )
    
    for item in items:
        rank = item["rank"]
        print(f"   So-VITS Rank {rank}...")
        assets["items"][rank]["voice"] = services.generate_audio_sovits(
            item['script'], channel_conf, f"rank{rank}_voice_{timestamp}.wav", output_dir
        )

    # ==========================================
    # Phase 2: 背景動画一括生成 (ComfyUI - High VRAM)
    # VRAMを占有するため、他の処理と重ねない
    # ==========================================
    print("\n🎨 [Phase 2] 背景動画一括生成中 (ComfyUI)...")
    
    assets["intro"]["bg"] = services.generate_background_video(
        script_data["intro_visual"], f"intro_bg_{timestamp}", output_dir
    )
    
    for item in items:
        rank = item["rank"]
        print(f"   ComfyUI Rank {rank}...")
        assets["items"][rank]["bg"] = services.generate_background_video(
            item.get('visual_query', 'background'), f"rank{rank}_bg_{timestamp}", output_dir
        )

    # ==========================================
    # Phase 3: 動画編集・結合 (CPU Bound)
    # 素材は揃ったので結合する
    # ==========================================
    print("\n🔗 [Phase 3] 動画結合編集 (CPU)...")
    clips = []

    # Intro
    if assets["intro"]["bg"] and assets["intro"]["voice"]:
        clip = _create_safe_clip(
            assets["intro"]["bg"], assets["intro"]["voice"], None, script_data, is_intro=True
        )
        if clip: clips.append(clip)

    # Ranking
    for item in items:
        rank = item["rank"]
        bg = assets["items"][rank]["bg"]
        voice = assets["items"][rank]["voice"]
        if bg and voice:
            clip = _create_safe_clip(bg, voice, item, script_data, is_intro=False)
            if clip: clips.append(clip)

    if not clips: return None

    final_output = os.path.join(output_dir, f"VIRAL_RANKING_{timestamp}.mp4")
    
    try:
        # 結合
        final_clip = concatenate_videoclips(clips, method="compose")
        # 書き出し (CPU全開)
        final_clip.write_videofile(
            final_output, fps=30, codec="libx264", audio_codec="aac", audio_fps=44100,
            preset="ultrafast", threads=os.cpu_count() or 4
        )
        return final_output
    except Exception as e:
        print(f"❌ 書き出しエラー: {e}")
        return None