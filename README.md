# ⚡ YT-Shorts Pro: AI-Powered Viral Shorts Generator

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.9+-blue?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Google%20Gemini-AI--Driven-orange?style=for-the-badge&logo=google-gemini&logoColor=white" alt="Gemini AI">
  <img src="https://img.shields.io/badge/FFmpeg-Processed-green?style=for-the-badge&logo=ffmpeg&logoColor=white" alt="FFmpeg">
  <img src="https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge" alt="License">
</p>

---

**YT-Shorts Pro** is a high-performance, professional-grade CLI ecosystem designed to transform long-form YouTube content into viral, high-engagement Shorts, TikToks, and Reels. By leveraging **YouTube Engagement Heatmaps** and **Google Gemini 1.5 Flash**, it autonomously identifies peak viral moments, crafts compelling hooks, and performs frame-accurate vertical cropping.

---

## 📖 Table of Contents
- [✨ Key Features](#-key-features)
- [🧠 How It Works](#-how-it-works)
- [🛠️ Installation](#-installation)
- [⚙️ Configuration](#-configuration)
- [🚀 Usage Guide](#-usage-guide)
- [📂 Project Structure](#-project-structure)
- [🤝 Contributing](#-contributing)
- [📜 License](#-license)

---

## ✨ Key Features

- 🎯 **Heatmap Precision:** Scans YouTube engagement data to find "Most Replayed" segments automatically.
- 🧠 **Gemini AI Intelligence:** Analyzes transcripts and metadata to select moments with the highest retention probability.
- ✂️ **Smart Clipping & Cropping:** Frame-accurate cutting with automatic 9:16 vertical centering using `ffmpeg`.
- 📝 **Viral Metadata Suite:** Generates AI-optimized titles, hooks, descriptions, and hashtags for every clip.
- 🍪 **Advanced Authentication:** Built-in cookie management to bypass YouTube's automated request detection.
- 🎨 **Terminal Dashboard:** A rich, interactive TUI (Terminal User Interface) with progress bars and live status tracking.
- 🚀 **Batch Processing:** Generate up to 15 unique viral clips from a single video in one execution.

---

## 🧠 How It Works

1. **Extraction:** The tool fetches video metadata and engagement heatmap data via `yt-dlp`.
2. **Analysis:** Heatmap peaks are cross-referenced with Gemini AI's linguistic analysis of the transcript.
3. **Selection:** AI ranks the top segments based on viral potential and crafts a "Hook Strategy" for each.
4. **Processing:** `ffmpeg` performs a precise cut and applies a vertical crop filter (1080x1920).
5. **Delivery:** Clips are exported along with a detailed metadata TXT and a JSON analysis report.

---

## 🛠️ Installation

### 1. System Dependencies
You must have **FFmpeg** installed on your system.

| OS | Command |
| :--- | :--- |
| **macOS** | `brew install ffmpeg` |
| **Ubuntu/Debian** | `sudo apt install ffmpeg` |
| **Windows** | `choco install ffmpeg` |

### 2. Project Setup
```bash
# Clone the repository
git clone https://github.com/your-username/yt-shorts-pro.git
cd yt-shorts-pro

# Install Python requirements
pip install -r requirements.txt
```

---

## ⚙️ Configuration

### 1. Gemini API Key
Obtain a free API key from [Google AI Studio](https://aistudio.google.com/) and add it within the app's **API Settings** menu or via an `.env` file:
```bash
cp .env.example .env
# Edit .env and paste your key
```

### 2. Cookie Configuration (Critical for Stability)
To avoid being flagged as a bot by YouTube, use the built-in **Cookie Settings** menu:
- Select your browser (Chrome, Firefox, etc.) to automatically sync your session.
- Or provide a path to a `cookies.txt` file.

---

## 🚀 Usage Guide

Start the interactive dashboard:
```bash
python yt_shorts.py
```

### Main Workflow:
1. **🎬 Create Shorts:** Paste a YouTube URL and let the AI do the heavy lifting.
2. **Review:** Browse the AI-selected clips, their viral scores, and hook descriptions.
3. **Export:** Choose your output directory and start the batch download/process.

---

## 📂 Project Structure

```text
yt-shorts-pro/
├── yt_shorts.py         # Core Application & TUI logic
├── requirements.txt     # Dependency manifest
├── .env.example         # Environment template
├── LICENSE             # MIT License
├── README.md           # Professional Documentation
└── outputs/            # Auto-generated clips & reports
```

---

## 🤝 Contributing

We welcome contributions to improve AI prompts, video processing filters, or the UI dashboard!
1. Fork the Project.
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`).
3. Commit your Changes (`git commit -m 'Add some AmazingFeature'`).
4. Push to the Branch (`git push origin feature/AmazingFeature`).
5. Open a Pull Request.

---

## 📜 License

Distributed under the MIT License. See `LICENSE` for more information.

<p align="center">
  <br>
  Developed with ❤️ for the Content Creator Community
</p>
