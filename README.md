# Project Novise: Automated YouTube Shorts Generator

テキストの生成から、音声合成、画像・動画生成、動画編集までを完全自動化し、YouTubeショート動画（縦型動画）を量産するローカルAIシステムです。

## 🚀 Overview (概要)
このプロジェクトは、複数の生成AI技術を組み合わせ、動画制作のパイプラインを自動化することを目的としています。
Ollamaを用いたLLMによる台本作成、GPT-SoVITSによる高品質な音声合成、ComfyUI (Stable Video Diffusion) およびWikimedia APIを用いた背景素材の自動収集・生成を行い、MoviePyでリップシンク付きのアバター動画として合成・書き出しを行います。

## 🛠 Technology Stack (技術スタック)
- **言語**: Python 3.x
- **台本生成**: Ollama (Local LLM: DeepSeek-14b / Qwen2.5)
- **音声合成**: GPT-SoVITS (Gradio API連携)
- **画像/動画生成**: ComfyUI (Stable Video Diffusion), Wikimedia API
- **動画編集・合成**: MoviePy, FFmpeg, NumPy (音声波形解析によるリップシンク)
- **リソース管理**: psutil, subprocess

## 💡 Key Features (主な機能)
1. **完全自動パイプライン**: 
   テーマを指定するだけで、LLMが台本を作成し、素材を生成・収集し、1本の動画としてエンコードするまでを無人で実行します。
2. **VRAMリソースの最適化 (動的ロード/アンロード)**: 
   LLM (Ollama) と動画生成モデル (ComfyUI) が限られたGPUメモリ（VRAM）を奪い合わないよう、各プロセス間でAPIを通じてモデルのアンロードを行い、メモリを効率的に管理しています。
3. **ベクトル演算による高速リップシンク**: 
   音声波形（RMS）をNumPyを用いて一括計算し、計算量 $O(1)$ でアバターの口の開閉アニメーション（Idle/Talk）を生成・合成する処理を実装しています。
4. **モジュール指向設計**: 
   台本生成 (`services`), 動画編集 (`video_engine`), ユーティリティ (`utils`) など機能を分割し、保守性と拡張性を高めています。

## ⚙️ How it Works (処理フロー)
1. `main_ver4.py` を実行し、クリーンアップ処理を実施。
2. LLMが指定されたカテゴリ（例: "世界の〇〇な動物"）に基づき、JSON形式で台本とプロンプトを生成。
3. GPT-SoVITS APIへリクエストを送り、セリフごとの音声ファイル（WAV）を生成。
4. Wikimedia APIで画像を検索し、ComfyUI(SVD)へ送って背景用の短い動画（MP4）を生成。
5. MoviePyを用いて、背景動画、音声、アバター映像、テロップ（順位やキーワード）をタイムライン上で結合し、最終的なショート動画を出力。