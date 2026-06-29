import os
import time
import asyncio
import config_youtube as config
import utils__youtube as utils__youtube
import services__youtube as services
import video_engine_youtube as video_engine_youtube

# 初期化
utils__youtube.setup_ffmpeg()

async def main():
    # ★設定
    NUM_VIDEOS = 1
    
    # --- 開始前お掃除 ---
    all_output_dirs = [conf["out_putdir"] for conf in config.CHANNELS.values()]
    utils__youtube.perform_initial_cleanup(all_output_dirs)
    
    for i in range(NUM_VIDEOS):
        print(f"\n🎥 === Project Novise: 自動生成 {i+1} / {NUM_VIDEOS} 本目 ===")
        
        for name, channel_conf in config.CHANNELS.items():
            output_dir = channel_conf["out_putdir"]
            os.makedirs(output_dir, exist_ok=True)
            current_timestamp = int(time.time())

            # 1. ネタ出し & 台本生成 (Ollama)
            # ※ generate_script_local内部でVRAM解放(unload_ollama)が走るようになりました
            script_data = services.generate_script_local(channel_conf)
            if not script_data:
                print("⚠️ 台本生成失敗。スキップ。")
                continue
            
            print(f"📖 タイトル: {script_data['title']}")
            utils__youtube.save_metadata_to_file(script_data, f"metadata_{current_timestamp}.txt", output_dir)

            # 2. 動画生成 (バッチ処理: Voice -> Video -> Edit)
            final_path = await video_engine_youtube.assemble_viral_video(
                script_data, channel_conf, output_dir, current_timestamp
            )
            
            if final_path:
                utils__youtube.save_history(script_data)
                print(f"\n✨ {i+1}本目 完成! -> {final_path}")
            
            print("💤 クールダウン (10秒)...")
            time.sleep(10)

if __name__ == "__main__":
    asyncio.run(main())