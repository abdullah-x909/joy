#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                         YT-SHORTS PRO - AI Shorts Generator                  ║
║                    Professional YouTube → Viral Shorts Creator               ║
║                         Powered by Google Gemini AI                          ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import os
import sys
import json
import re
import subprocess
import shutil
import time
import hashlib
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, asdict
from enum import Enum
from concurrent.futures import ThreadPoolExecutor, as_completed

# ──────────────────────────────────────────────────────────────────────────────
# Dependency Management
# ──────────────────────────────────────────────────────────────────────────────

def install_if_missing(package: str, import_name: Optional[str] = None) -> None:
    """Install pip package if not available."""
    import_name = import_name or package
    try:
        __import__(import_name)
    except ImportError:
        print(f"  📦 Installing {package}...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", package, "-q"])

def bootstrap_dependencies() -> None:
    """Install all required dependencies."""
    dependencies = [
        ("google-generativeai", "google.generativeai"),
        ("yt-dlp", "yt_dlp"),
        ("rich", "rich"),
        ("requests", "requests"),
        ("tqdm", "tqdm"),
        ("colorama", "colorama"),
    ]
    
    print("\n  🔍 Checking dependencies...")
    for pkg, imp in dependencies:
        install_if_missing(pkg, imp)
    print("  ✅ All dependencies ready.\n")

bootstrap_dependencies()

# ──────────────────────────────────────────────────────────────────────────────
# Imports
# ──────────────────────────────────────────────────────────────────────────────

import google.generativeai as genai
import yt_dlp
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt, IntPrompt, Confirm
from rich.progress import (
    Progress, SpinnerColumn, TextColumn, BarColumn, 
    TimeElapsedColumn
)
from rich.text import Text
from rich import box
from rich.align import Align
from rich.markdown import Markdown
from colorama import init, Fore, Style

# Initialize colorama
init(autoreset=True)

# ──────────────────────────────────────────────────────────────────────────────
# Configuration & Constants
# ──────────────────────────────────────────────────────────────────────────────

APP_NAME = "YT-Shorts Pro"
APP_VERSION = "2.0.0"
CONFIG_PATH = Path.home() / ".config" / "yt_shorts_pro" / "config.json"
CACHE_DIR = Path.home() / ".cache" / "yt_shorts_pro"
LOG_DIR = Path.home() / ".local" / "share" / "yt_shorts_pro" / "logs"

# Ensure directories exist
CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
CACHE_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "yt_shorts.log")
    ]
)
logger = logging.getLogger(__name__)

console = Console()

# Constants
MAX_SHORTS_PER_VIDEO = 15
MIN_CLIP_DURATION = 30
MAX_CLIP_DURATION = 90
DEFAULT_OUTPUT_DIR = Path.home() / "YT_Shorts_Pro"
GEMINI_MODEL = "gemini-1.5-flash"

# ──────────────────────────────────────────────────────────────────────────────
# Data Models
# ──────────────────────────────────────────────────────────────────────────────

class ViralScore(Enum):
    """Viral potential scoring."""
    VIRAL = (9, 10, "🚀 VIRAL", "bright_red")
    HIGH = (7, 8, "🔥 HIGH", "bright_yellow")
    MEDIUM = (5, 6, "📊 MEDIUM", "yellow")
    LOW = (0, 4, "⚠️ LOW", "dim")

    @classmethod
    def get_score_info(cls, score: float) -> Tuple[str, str]:
        for status in cls:
            if status.value[0] <= score <= status.value[1]:
                return status.value[2], status.value[3]
        return "UNKNOWN", "white"

@dataclass
class ShortClip:
    """Represents a generated short clip."""
    short_number: int
    title: str
    timestamp_start: str
    timestamp_end: str
    duration_seconds: int
    viral_score: float
    hook: str
    description: str
    tags: List[str]
    captions: List[Dict[str, str]]
    edit_notes: str
    aspect_ratio: str
    why_viral: str
    
    def get_viral_indicator(self) -> Tuple[str, str]:
        return ViralScore.get_score_info(self.viral_score)
    
    def to_dict(self) -> dict:
        return asdict(self)

@dataclass
class VideoInfo:
    """YouTube video metadata."""
    url: str
    title: str
    channel: str
    duration: int
    views: int
    likes: Optional[int]
    description: str
    tags: List[str]
    thumbnail: str
    video_id: str
    
    @property
    def duration_str(self) -> str:
        return seconds_to_timecode(self.duration)

# ──────────────────────────────────────────────────────────────────────────────
# Utility Functions
# ──────────────────────────────────────────────────────────────────────────────

def seconds_to_timecode(seconds: int) -> str:
    """Convert seconds to HH:MM:SS format."""
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"

def timecode_to_seconds(timecode: str) -> int:
    """Convert HH:MM:SS or MM:SS to seconds."""
    parts = timecode.strip().split(":")
    parts = [int(p) for p in parts]
    
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    elif len(parts) == 2:
        return parts[0] * 60 + parts[1]
    return parts[0]

def sanitize_filename(name: str, max_length: int = 50) -> str:
    """Sanitize filename for filesystem compatibility."""
    sanitized = re.sub(r'[<>:"/\\|?*]', '', name)
    sanitized = re.sub(r'[\s]+', '_', sanitized)
    sanitized = sanitized.encode('ascii', 'ignore').decode('ascii')
    if len(sanitized) > max_length:
        sanitized = sanitized[:max_length]
    return sanitized.strip('_')

def generate_cache_key(url: str, params: str = "") -> str:
    """Generate cache key for URL."""
    content = f"{url}:{params}"
    return hashlib.md5(content.encode()).hexdigest()

def check_ffmpeg() -> bool:
    """Verify ffmpeg is installed and accessible."""
    return shutil.which("ffmpeg") is not None

def get_ffmpeg_version() -> Optional[str]:
    """Get ffmpeg version if installed."""
    try:
        result = subprocess.run(
            ["ffmpeg", "-version"], 
            capture_output=True, 
            text=True, 
            check=False
        )
        if result.returncode == 0:
            version_line = result.stdout.split('\n')[0]
            return version_line
    except Exception:
        pass
    return None

# ──────────────────────────────────────────────────────────────────────────────
# Configuration Management
# ──────────────────────────────────────────────────────────────────────────────

class ConfigManager:
    """Manages application configuration."""
    
    DEFAULT_CONFIG = {
        "api_keys": [],
        "active_key_index": 0,
        "output_dir": str(DEFAULT_OUTPUT_DIR),
        "auto_download": True,
        "max_concurrent_downloads": 3,
        "default_format": "mp4",
        "resolution": "1080",
        "use_cookies": False,
        "cookies_file": "",
        "browser_cookies": "chrome",
        "delay_between_requests": 5,
        "theme": "dark"
    }
    
    def __init__(self):
        self.config = self.load()
    
    def load(self) -> Dict:
        """Load configuration from disk."""
        if CONFIG_PATH.exists():
            try:
                return json.loads(CONFIG_PATH.read_text())
            except Exception as e:
                logger.error(f"Failed to load config: {e}")
        return self.DEFAULT_CONFIG.copy()
    
    def save(self) -> None:
        """Save configuration to disk."""
        CONFIG_PATH.write_text(json.dumps(self.config, indent=2))
    
    def get_active_key(self) -> Optional[Dict]:
        """Get active API key."""
        keys = self.config.get("api_keys", [])
        idx = self.config.get("active_key_index", 0)
        if keys and 0 <= idx < len(keys):
            return keys[idx]
        return None
    
    def add_api_key(self, name: str, key: str) -> None:
        """Add new API key."""
        self.config.setdefault("api_keys", []).append({"name": name, "key": key})
        if len(self.config["api_keys"]) == 1:
            self.config["active_key_index"] = 0
        self.save()
    
    def remove_api_key(self, index: int) -> bool:
        """Remove API key by index."""
        if 0 <= index < len(self.config.get("api_keys", [])):
            self.config["api_keys"].pop(index)
            self.config["active_key_index"] = 0
            self.save()
            return True
        return False
    
    def set_active_key(self, index: int) -> bool:
        """Set active API key by index."""
        if 0 <= index < len(self.config.get("api_keys", [])):
            self.config["active_key_index"] = index
            self.save()
            return True
        return False

# ──────────────────────────────────────────────────────────────────────────────
# YouTube Integration with Cookie Support
# ──────────────────────────────────────────────────────────────────────────────

class YouTubeExtractor:
    """Handles YouTube video extraction with cookie support."""
    
    def __init__(self, config: ConfigManager):
        self.config = config
        self._setup_ydl_opts()
    
    def _setup_ydl_opts(self):
        """Setup yt-dlp options with cookie handling."""
        self.ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "extract_flat": False,
            "extractor_args": {
                "youtube": {
                    "player_client": ["android", "ios"],
                    "skip": ["hls", "dash"]
                }
            },
            "sleep_interval": self.config.config.get("delay_between_requests", 5),
            "max_sleep_interval": 10,
            "sleep_interval_requests": 1,
        }
        
        # Add cookie support if configured
        if self.config.config.get("use_cookies", False):
            cookies_file = self.config.config.get("cookies_file", "")
            if cookies_file and Path(cookies_file).exists():
                self.ydl_opts["cookiefile"] = cookies_file
                logger.info(f"Using cookies file: {cookies_file}")
            else:
                # Try browser cookies
                browser = self.config.config.get("browser_cookies", "chrome")
                self.ydl_opts["cookiesfrombrowser"] = (browser,)
                logger.info(f"Using cookies from browser: {browser}")
    
    def extract_info(self, url: str) -> VideoInfo:
        """Extract video information with retry logic."""
        cache_key = generate_cache_key(url, "video_info")
        
        for attempt in range(3):
            try:
                with yt_dlp.YoutubeDL(self.ydl_opts) as ydl:
                    info = ydl.extract_info(url, download=False)
                    
                    video_info = VideoInfo(
                        url=url,
                        title=info.get("title", ""),
                        channel=info.get("uploader", ""),
                        duration=info.get("duration", 0),
                        views=info.get("view_count", 0),
                        likes=info.get("like_count"),
                        description=(info.get("description") or "")[:5000],
                        tags=info.get("tags", [])[:20],
                        thumbnail=info.get("thumbnail", ""),
                        video_id=info.get("id", "")
                    )
                    
                    return video_info
                    
            except Exception as e:
                error_msg = str(e)
                logger.error(f"Attempt {attempt + 1} failed: {error_msg}")
                
                if "Sign in to confirm" in error_msg or "bot" in error_msg.lower():
                    if attempt == 0:
                        console.print("\n[bold yellow]⚠️ YouTube is blocking automated access[/bold yellow]")
                        console.print("\n[cyan]Solutions:[/cyan]")
                        console.print("  1. Configure cookies in API Settings")
                        console.print("  2. Use a VPN/proxy")
                        console.print("  3. Wait a few minutes and try again\n")
                        
                        if Confirm.ask("  Would you like to configure cookies now?", default=True):
                            return None  # Signal to go to cookie config
                
                if attempt == 2:
                    raise RuntimeError(f"Failed to fetch video after 3 attempts: {error_msg}")
                
                time.sleep(5)  # Wait before retry
        
        raise RuntimeError("Failed to extract video info")
    
    def get_heatmap(self, url: str) -> List[Dict]:
        """Extract engagement heatmap data."""
        cache_key = generate_cache_key(url, "heatmap")
        
        try:
            with yt_dlp.YoutubeDL(self.ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                return info.get("heatmap", [])
        except Exception as e:
            logger.warning(f"Failed to extract heatmap: {e}")
            return []

# ──────────────────────────────────────────────────────────────────────────────
# AI Analysis Engine
# ──────────────────────────────────────────────────────────────────────────────

class GeminiAnalyzer:
    """Uses Gemini AI to analyze and extract viral moments."""
    
    PROMPT_TEMPLATE = """You are a professional YouTube Shorts editor with expertise in viral content creation.

VIDEO METADATA:
- Title: {title}
- Channel: {channel}
- Duration: {duration}
- Views: {views:,}

ENGAGEMENT HEATMAP (most replayed moments):
{heatmap}

ANALYSIS REQUIREMENTS:
Identify {n_shorts} optimal clips for YouTube Shorts (30-90 seconds each).

CRITERIA:
1. Strong hook within first 3 seconds
2. High retention potential
3. Clear narrative or value
4. Suitable for vertical format
5. Based on heatmap data when available

RESPONSE FORMAT (JSON array only, no markdown):
[
  {{
    "title": "Compelling Short Title (max 60 chars)",
    "start_time": "HH:MM:SS",
    "end_time": "HH:MM:SS",
    "viral_score": 8.5,
    "hook": "Description of opening hook (max 100 chars)",
    "description": "YouTube description with emojis and hashtags (max 200 chars)",
    "tags": ["tag1", "tag2", "tag3"],
    "caption_timing": [
      {{"time": "00:00:00", "text": "Opening line"}},
      {{"time": "00:00:05", "text": "Key point"}}
    ],
    "edit_suggestions": "Specific editing notes",
    "viral_reason": "Why this clip will perform well"
  }}
]

Generate {n_shorts} unique viral moments. Be specific."""
    
    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(GEMINI_MODEL)
    
    def analyze(self, video_info: VideoInfo, heatmap: List[Dict], num_shorts: int) -> List[ShortClip]:
        """Analyze video and extract viral clip suggestions."""
        
        heatmap_summary = self._format_heatmap(heatmap)
        
        prompt = self.PROMPT_TEMPLATE.format(
            title=video_info.title,
            channel=video_info.channel,
            duration=video_info.duration_str,
            views=video_info.views,
            heatmap=heatmap_summary,
            n_shorts=num_shorts
        )
        
        for attempt in range(3):
            try:
                response = self.model.generate_content(prompt)
                clips_data = self._parse_response(response.text)
                
                if clips_data:
                    return self._create_clip_objects(clips_data)
                    
            except Exception as e:
                logger.warning(f"AI analysis attempt {attempt + 1} failed: {e}")
                if attempt == 2:
                    raise RuntimeError(f"AI analysis failed: {str(e)}")
                time.sleep(2)
        
        raise RuntimeError("Failed to get valid response from AI")
    
    def _format_heatmap(self, heatmap: List[Dict]) -> str:
        """Format heatmap data for prompt."""
        if not heatmap:
            return "No heatmap data available. Analyze content structure instead."
        
        sorted_heatmap = sorted(heatmap, key=lambda x: x.get("value", 0), reverse=True)[:15]
        
        lines = ["Top engagement moments:"]
        for segment in sorted_heatmap:
            start = int(segment.get("start_time", 0))
            end = int(segment.get("end_time", start + 10))
            value = segment.get("value", 0)
            lines.append(f"  {seconds_to_timecode(start)} → {seconds_to_timecode(end)} (score: {value:.2f})")
        
        return "\n".join(lines)
    
    def _parse_response(self, text: str) -> Optional[List[Dict]]:
        """Parse AI response to extract JSON data."""
        json_match = re.search(r'\[[\s\S]*\]', text)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass
        
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        
        return None
    
    def _create_clip_objects(self, clips_data: List[Dict]) -> List[ShortClip]:
        """Convert JSON data to ShortClip objects."""
        clips = []
        
        for i, data in enumerate(clips_data):
            required = ["start_time", "end_time"]
            missing = [f for f in required if f not in data]
            if missing:
                logger.warning(f"Missing required fields: {missing}")
                continue
            
            start_sec = timecode_to_seconds(data["start_time"])
            end_sec = timecode_to_seconds(data["end_time"])
            duration = end_sec - start_sec
            
            if duration < MIN_CLIP_DURATION or duration > MAX_CLIP_DURATION:
                logger.warning(f"Clip duration {duration}s outside allowed range")
                continue
            
            clip = ShortClip(
                short_number=i + 1,
                title=data.get("title", f"Viral Clip {i + 1}")[:60],
                timestamp_start=data["start_time"],
                timestamp_end=data["end_time"],
                duration_seconds=duration,
                viral_score=float(data.get("viral_score", 7.0)),
                hook=data.get("hook", "Engaging content starts now")[:100],
                description=data.get("description", "")[:200],
                tags=data.get("tags", [])[:10],
                captions=data.get("caption_timing", []),
                edit_notes=data.get("edit_suggestions", ""),
                aspect_ratio="9:16",
                why_viral=data.get("viral_reason", "")
            )
            clips.append(clip)
        
        return clips

# ──────────────────────────────────────────────────────────────────────────────
# Video Download & Processing
# ──────────────────────────────────────────────────────────────────────────────

class VideoProcessor:
    """Handles video downloading and clipping."""
    
    def __init__(self, output_dir: Path, max_concurrent: int = 3, config: ConfigManager = None):
        self.output_dir = Path(output_dir)
        self.max_concurrent = max_concurrent
        self.config = config
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def _get_ydl_opts(self):
        """Get yt-dlp options with cookie support."""
        opts = {
            "quiet": True,
            "no_warnings": True,
            "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
            "extractor_args": {
                "youtube": {
                    "player_client": ["android", "ios"]
                }
            }
        }
        
        if self.config and self.config.config.get("use_cookies", False):
            cookies_file = self.config.config.get("cookies_file", "")
            if cookies_file and Path(cookies_file).exists():
                opts["cookiefile"] = cookies_file
            else:
                browser = self.config.config.get("browser_cookies", "chrome")
                opts["cookiesfrombrowser"] = (browser,)
        
        return opts
    
    def download_clip(self, url: str, clip: ShortClip) -> Optional[Path]:
        """Download and process a single clip."""
        
        session_dir = self.output_dir / sanitize_filename(f"{clip.title[:40]}")
        session_dir.mkdir(parents=True, exist_ok=True)
        
        output_file = session_dir / f"{sanitize_filename(clip.title)}.mp4"
        
        if output_file.exists():
            logger.info(f"Clip already exists: {output_file}")
            return output_file
        
        try:
            start_sec = timecode_to_seconds(clip.timestamp_start)
            end_sec = timecode_to_seconds(clip.timestamp_end)
            
            # Use ffmpeg directly for precise cutting
            cmd = [
                "ffmpeg", "-y",
                "-ss", str(start_sec),
                "-i", url,
                "-t", str(clip.duration_seconds),
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "23",
                "-c:a", "aac",
                "-b:a", "128k",
                "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2",
                str(output_file)
            ]
            
            # Note: This requires yt-dlp to get the actual video URL first
            # For now, use yt-dlp to download then convert
            ydl_opts = self._get_ydl_opts()
            ydl_opts.update({
                "outtmpl": str(session_dir / "temp_%(id)s.%(ext)s"),
                "external_downloader": "ffmpeg",
                "external_downloader_args": {
                    "ffmpeg_i": ["-ss", str(start_sec), "-to", str(end_sec)]
                }
            })
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                downloaded = ydl.prepare_filename(info)
                
                downloaded_path = Path(downloaded)
                if not downloaded_path.exists():
                    downloaded_path = downloaded_path.with_suffix(".mp4")
                
                if downloaded_path.exists():
                    downloaded_path.rename(output_file)
                    return output_file
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to download clip {clip.title}: {e}")
            return None
    
    def download_multiple(self, url: str, clips: List[ShortClip]) -> List[Tuple[ShortClip, Optional[Path]]]:
        """Download multiple clips concurrently."""
        results = []
        
        with ThreadPoolExecutor(max_workers=self.max_concurrent) as executor:
            futures = {
                executor.submit(self.download_clip, url, clip): clip 
                for clip in clips
            }
            
            for future in as_completed(futures):
                clip = futures[future]
                try:
                    path = future.result()
                    results.append((clip, path))
                    if path:
                        console.print(f"  ✅ Downloaded: {clip.title[:40]}")
                    else:
                        console.print(f"  ❌ Failed: {clip.title[:40]}")
                except Exception as e:
                    logger.error(f"Failed to process {clip.title}: {e}")
                    results.append((clip, None))
        
        return results

# ──────────────────────────────────────────────────────────────────────────────
# Report Generation
# ──────────────────────────────────────────────────────────────────────────────

class ReportGenerator:
    """Generates reports and metadata files."""
    
    @staticmethod
    def generate_metadata(clip: ShortClip, output_dir: Path) -> Path:
        """Generate metadata text file for a clip."""
        metadata_file = output_dir / f"{sanitize_filename(clip.title)}_metadata.txt"
        
        viral_indicator, viral_color = clip.get_viral_indicator()
        
        content = f"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                        YT-SHORTS PRO - Clip Metadata                         ║
╚══════════════════════════════════════════════════════════════════════════════╝

📹 CLIP INFORMATION
────────────────────────────────────────────────────────────────────────────────
Title:          {clip.title}
Short #:        {clip.short_number}
Duration:       {clip.duration_seconds} seconds ({clip.timestamp_start} → {clip.timestamp_end})
Aspect Ratio:   {clip.aspect_ratio}
Viral Score:    {clip.viral_score}/10 [{viral_indicator}]

🎯 VIRAL ANALYSIS
────────────────────────────────────────────────────────────────────────────────
Hook (3 sec):   {clip.hook}
Why Viral:      {clip.why_viral}

📝 DESCRIPTION & TAGS
────────────────────────────────────────────────────────────────────────────────
Description:
{clip.description}

Tags:
{', '.join(f'#{tag}' for tag in clip.tags)}

💬 CAPTIONS (with timestamps)
────────────────────────────────────────────────────────────────────────────────
{ReportGenerator._format_captions(clip.captions)}

✂️ EDITING NOTES
────────────────────────────────────────────────────────────────────────────────
{clip.edit_notes}

════════════════════════════════════════════════════════════════════════════════
Generated by YT-Shorts Pro v{APP_VERSION} • {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
════════════════════════════════════════════════════════════════════════════════
"""
        
        metadata_file.write_text(content, encoding="utf-8")
        return metadata_file
    
    @staticmethod
    def _format_captions(captions: List[Dict]) -> str:
        """Format captions for display."""
        if not captions:
            return "  No caption data available"
        
        lines = []
        for cap in captions:
            time = cap.get("time", "00:00:00")
            text = cap.get("text", "")
            lines.append(f"  [{time}] {text}")
        return "\n".join(lines)
    
    @staticmethod
    def generate_json_report(clips: List[ShortClip], video_info: VideoInfo, output_dir: Path) -> Path:
        """Generate JSON report with all data."""
        report = {
            "generated_at": datetime.now().isoformat(),
            "version": APP_VERSION,
            "source_video": {
                "url": video_info.url,
                "title": video_info.title,
                "channel": video_info.channel,
                "duration": video_info.duration,
                "views": video_info.views,
                "video_id": video_info.video_id
            },
            "clips": [clip.to_dict() for clip in clips],
            "statistics": {
                "total_clips": len(clips),
                "average_duration": sum(c.duration_seconds for c in clips) / len(clips) if clips else 0,
                "average_viral_score": sum(c.viral_score for c in clips) / len(clips) if clips else 0
            }
        }
        
        report_file = output_dir / "analysis_report.json"
        report_file.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        return report_file

# ──────────────────────────────────────────────────────────────────────────────
# UI Components
# ──────────────────────────────────────────────────────────────────────────────

class UserInterface:
    """Handles all user interface interactions."""
    
    @staticmethod
    def clear_screen():
        """Clear terminal screen."""
        os.system('cls' if os.name == 'nt' else 'clear')
    
    @staticmethod
    def print_banner():
        """Display application banner."""
        banner = f"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║   ██╗   ██╗████████╗    ███████╗██╗  ██╗ ██████╗ ██████╗ ████████╗███████╗   ║
║   ╚██╗ ██╔╝╚══██╔══╝    ██╔════╝██║  ██║██╔═══██╗██╔══██╗╚══██╔══╝██╔════╝   ║
║    ╚████╔╝    ██║       ███████╗███████║██║   ██║██████╔╝   ██║   ███████╗   ║
║     ╚██╔╝     ██║       ╚════██║██╔══██║██║   ██║██╔══██╗   ██║   ╚════██║   ║
║      ██║      ██║       ███████║██║  ██║╚██████╔╝██║  ██║   ██║   ███████║   ║
║      ╚═╝      ╚═╝       ╚══════╝╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝   ╚═╝   ╚══════╝   ║
║                                                                              ║
║                    PROFESSIONAL AI-POWERED SHORTS GENERATOR                  ║
║                              v{APP_VERSION}                                   ║
╚══════════════════════════════════════════════════════════════════════════════╝
        """
        console.print(Align.center(Text(banner, style="bold cyan")))
    
    @staticmethod
    def show_menu():
        """Display main menu."""
        menu = Table(box=box.HEAVY, border_style="bright_cyan", show_header=False, padding=(1, 2))
        menu.add_column(style="bold yellow", width=4)
        menu.add_column(style="bold white", width=30)
        menu.add_column(style="dim", width=40)
        
        menu.add_row("1", "🎬 Create Shorts", "Analyze video & generate viral clips")
        menu.add_row("2", "🔑 API Settings", "Configure Gemini API keys")
        menu.add_row("3", "🍪 Cookie Settings", "Configure YouTube cookies (fix bot detection)")
        menu.add_row("4", "⚙️ Preferences", "Application settings")
        menu.add_row("5", "🚪 Exit", "Quit application")
        
        console.print(Align.center(menu))
    
    @staticmethod
    def show_cookie_guide():
        """Display cookie configuration guide."""
        guide = """
[bold cyan]📖 How to Configure YouTube Cookies[/bold cyan]

[bold yellow]Why is this needed?[/bold yellow]
YouTube has implemented anti-bot protection. Using cookies from your browser 
helps verify you're a real user.

[bold yellow]Method 1: Use Browser Cookies (Recommended)[/bold yellow]
1. Make sure you're logged into YouTube in your browser
2. Select your browser in settings below
3. The tool will automatically extract cookies

[bold yellow]Method 2: Manual Cookie File[/bold yellow]
1. Install a browser extension like "Get cookies.txt LOCALLY"
2. Log into YouTube in your browser
3. Export cookies to a file
4. Provide the file path in settings

[bold yellow]Important Notes:[/bold yellow]
• Use a private/incognito window for better results
• Don't close the browser tab while exporting
• Cookies may expire after a few hours/days
• Re-export cookies if you get errors

[bold yellow]Privacy Note:[/bold yellow]
Your cookies are stored locally and only used for YouTube requests.
They are never shared or uploaded anywhere.

[dim]Press Enter to continue...[/dim]
"""
        console.print(Markdown(guide))
        Prompt.ask("")

# ──────────────────────────────────────────────────────────────────────────────
# Main Application
# ──────────────────────────────────────────────────────────────────────────────

class YouTubeShortsPro:
    """Main application class."""
    
    def __init__(self):
        self.config = ConfigManager()
        self.ui = UserInterface()
        self.youtube = YouTubeExtractor(self.config)
        self.running = True
    
    def run(self):
        """Main application loop."""
        while self.running:
            self.ui.clear_screen()
            self.ui.print_banner()
            self.ui.show_menu()
            
            choice = Prompt.ask("\n  [bold yellow]Select option[/bold yellow]", choices=["1", "2", "3", "4", "5"])
            
            if choice == "1":
                self.create_shorts()
            elif choice == "2":
                self.api_settings()
            elif choice == "3":
                self.cookie_settings()
            elif choice == "4":
                self.preferences()
            elif choice == "5":
                self.running = False
                console.print("\n  [bold magenta]Thank you for using YT-Shorts Pro! 🎬[/bold magenta]\n")
    
    def create_shorts(self):
        """Main workflow for creating shorts."""
        self.ui.clear_screen()
        self.ui.print_banner()
        
        # Check API key
        api_key = self.config.get_active_key()
        if not api_key:
            console.print(Panel(
                "[bold red]❌ No API key configured![/bold red]\n\nPlease add a Gemini API key in API Settings.",
                title="Error", border_style="red"
            ))
            Prompt.ask("\nPress Enter to continue")
            return
        
        # Check ffmpeg
        if not check_ffmpeg():
            console.print(Panel(
                "[bold yellow]⚠️ ffmpeg not found[/bold yellow]\n\n"
                "ffmpeg is required for video processing.\n"
                "Install it from: https://ffmpeg.org/download.html",
                title="Warning", border_style="yellow"
            ))
            if not Confirm.ask("\nContinue anyway?", default=False):
                return
        
        # Get YouTube URL
        console.print("\n[bold cyan]Step 1: Enter YouTube Video URL[/bold cyan]")
        url = Prompt.ask("  [bold yellow]📎 URL[/bold yellow]").strip()
        
        if not url:
            return
        
        # Extract video info
        console.print("\n[dim]Fetching video information...[/dim]")
        
        try:
            video_info = self.youtube.extract_info(url)
            if video_info is None:
                # User needs to configure cookies
                self.cookie_settings()
                return
            
            heatmap = self.youtube.get_heatmap(url)
        except Exception as e:
            console.print(f"\n[bold red]❌ Error: {e}[/bold red]")
            console.print("\n[cyan]Troubleshooting tips:[/cyan]")
            console.print("  1. Configure cookies in Cookie Settings (option 3)")
            console.print("  2. Try a different YouTube video")
            console.print("  3. Use a VPN if you're in a restricted region")
            console.print("  4. Wait a few minutes and try again\n")
            Prompt.ask("Press Enter to continue")
            return
        
        # Display video info
        console.print("\n[bold green]✓ Video loaded successfully![/bold green]\n")
        
        info_table = Table(box=box.ROUNDED, title="Video Information", border_style="cyan")
        info_table.add_column("Property", style="bold yellow")
        info_table.add_column("Value", style="white")
        
        info_table.add_row("Title", video_info.title[:60])
        info_table.add_row("Channel", video_info.channel)
        info_table.add_row("Duration", video_info.duration_str)
        info_table.add_row("Views", f"{video_info.views:,}")
        info_table.add_row("Heatmap", f"{len(heatmap)} segments available" if heatmap else "Not available")
        
        console.print(info_table)
        
        # Get number of shorts
        console.print("\n[bold cyan]Step 2: Select Number of Shorts[/bold cyan]")
        console.print("  [dim](Recommended: 3-8 shorts per video)[/dim]")
        
        max_shorts = min(MAX_SHORTS_PER_VIDEO, video_info.duration // MIN_CLIP_DURATION)
        if max_shorts < 1:
            console.print("[red]Video is too short for Shorts (minimum 30 seconds)[/red]")
            Prompt.ask("\nPress Enter to continue")
            return
            
        num_shorts = IntPrompt.ask(
            "  [bold yellow]Number of shorts[/bold yellow]",
            default=min(5, max_shorts),
            choices=[str(i) for i in range(1, max_shorts + 1)]
        )
        
        # Run AI analysis
        console.print(f"\n[bold cyan]Step 3: AI Analysis (Gemini)[/bold cyan]")
        console.print("  Analyzing video for viral moments...\n")
        
        analyzer = GeminiAnalyzer(api_key["key"])
        
        try:
            clips = analyzer.analyze(video_info, heatmap, num_shorts)
        except Exception as e:
            console.print(f"\n[bold red]❌ Analysis failed: {e}[/bold red]")
            Prompt.ask("\nPress Enter to continue")
            return
        
        # Display results
        console.print(f"\n[bold green]✓ Analysis complete! Found {len(clips)} viral clips[/bold green]\n")
        
        results_table = Table(box=box.ROUNDED, title="🎯 Viral Clips Identified", border_style="green")
        results_table.add_column("#", style="bold yellow", width=4)
        results_table.add_column("Title", style="bold white", width=35)
        results_table.add_column("Start", style="cyan", width=10)
        results_table.add_column("End", style="cyan", width=10)
        results_table.add_column("Score", style="bold magenta", width=10)
        
        for clip in clips:
            indicator, _ = clip.get_viral_indicator()
            results_table.add_row(
                str(clip.short_number),
                clip.title[:32],
                clip.timestamp_start,
                clip.timestamp_end,
                f"{clip.viral_score:.1f}/10 {indicator}"
            )
        
        console.print(results_table)
        
        # Select output directory
        console.print("\n[bold cyan]Step 4: Output Configuration[/bold cyan]")
        output_dir = Path(Prompt.ask(
            "  [bold yellow]Output directory[/bold yellow]",
            default=self.config.config.get("output_dir", str(DEFAULT_OUTPUT_DIR))
        ))
        
        session_dir = output_dir / sanitize_filename(video_info.title[:40])
        session_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate reports
        console.print("\n[bold cyan]Step 5: Generating Reports[/bold cyan]")
        
        json_file = ReportGenerator.generate_json_report(clips, video_info, session_dir)
        console.print(f"  ✓ JSON report: {json_file.name}")
        
        for clip in clips:
            metadata_file = ReportGenerator.generate_metadata(clip, session_dir)
            console.print(f"  ✓ Metadata: {metadata_file.name}")
        
        # Download clips
        if self.config.config.get("auto_download", True):
            console.print("\n[bold cyan]Step 6: Download Clips[/bold cyan]")
            download = Confirm.ask("  Download video clips?", default=True)
            
            if download:
                processor = VideoProcessor(
                    session_dir, 
                    self.config.config.get("max_concurrent_downloads", 3),
                    self.config
                )
                
                console.print("\n[dim]Downloading clips...[/dim]\n")
                results = processor.download_multiple(url, clips)
                
                successful = sum(1 for _, path in results if path is not None)
                console.print(f"\n[bold green]✓ Downloaded {successful}/{len(clips)} clips successfully![/bold green]")
        
        # Final summary
        console.print("\n[bold bright_green]✨ All done! ✨[/bold bright_green]")
        console.print(f"\n📁 Files saved to: {session_dir}")
        
        Prompt.ask("\nPress Enter to return to main menu")
    
    def api_settings(self):
        """Manage API keys."""
        while True:
            self.ui.clear_screen()
            self.ui.print_banner()
            console.print(Panel("[bold cyan]🔑 API KEY MANAGEMENT[/bold cyan]", border_style="cyan"))
            
            keys = self.config.config.get("api_keys", [])
            active_idx = self.config.config.get("active_key_index", 0)
            
            if keys:
                table = Table(box=box.ROUNDED, title="Configured API Keys", border_style="bright_cyan")
                table.add_column("#", style="bold yellow", width=4)
                table.add_column("Name", style="bold white", width=20)
                table.add_column("Key (masked)", style="dim", width=30)
                table.add_column("Status", style="bold", width=12)
                
                for i, key in enumerate(keys):
                    status = "✅ ACTIVE" if i == active_idx else "○ inactive"
                    masked_key = "*" * 24 + key["key"][-4:] if len(key["key"]) > 4 else "***"
                    table.add_row(str(i + 1), key["name"], masked_key, status)
                
                console.print(table)
            else:
                console.print("\n[dim]No API keys configured yet.[/dim]\n")
            
            console.print("\n[bold]Options:[/bold]")
            console.print("  1. Add new API key")
            console.print("  2. Remove API key")
            console.print("  3. Set active key")
            console.print("  4. Test active key")
            console.print("  5. Back to main menu")
            
            choice = Prompt.ask("\n  [bold yellow]Option[/bold yellow]", choices=["1", "2", "3", "4", "5"])
            
            if choice == "1":
                name = Prompt.ask("  Key name (e.g., Personal, Work)").strip()
                key = Prompt.ask("  Gemini API key").strip()
                
                if name and key:
                    self.config.add_api_key(name, key)
                    console.print(f"\n[green]✓ API key '{name}' added successfully![/green]")
                    time.sleep(1)
            
            elif choice == "2":
                if not keys:
                    console.print("\n[yellow]No keys to remove.[/yellow]")
                    time.sleep(1)
                    continue
                
                idx = IntPrompt.ask(f"  Remove key # (1-{len(keys)})")
                if self.config.remove_api_key(idx - 1):
                    console.print(f"\n[green]✓ Key removed successfully![/green]")
                else:
                    console.print("\n[red]Invalid key number.[/red]")
                time.sleep(1)
            
            elif choice == "3":
                if not keys:
                    console.print("\n[yellow]No keys configured.[/yellow]")
                    time.sleep(1)
                    continue
                
                idx = IntPrompt.ask(f"  Set active key # (1-{len(keys)})")
                if self.config.set_active_key(idx - 1):
                    console.print(f"\n[green]✓ Active key set to: {keys[idx-1]['name']}[/green]")
                else:
                    console.print("\n[red]Invalid key number.[/red]")
                time.sleep(1)
            
            elif choice == "4":
                api_key = self.config.get_active_key()
                if not api_key:
                    console.print("\n[yellow]No active API key.[/yellow]")
                    time.sleep(1)
                    continue
                
                console.print(f"\n[dim]Testing key: {api_key['name']}...[/dim]")
                try:
                    genai.configure(api_key=api_key["key"])
                    model = genai.GenerativeModel(GEMINI_MODEL)
                    response = model.generate_content("Say 'OK'")
                    
                    if response.text:
                        console.print(f"\n[bold green]✅ API key is valid and working![/bold green]")
                    else:
                        console.print(f"\n[bold red]❌ API key test failed.[/bold red]")
                except Exception as e:
                    console.print(f"\n[bold red]❌ Error: {str(e)}[/bold red]")
                
                time.sleep(2)
            
            elif choice == "5":
                break
    
    def cookie_settings(self):
        """Configure cookie settings for YouTube."""
        while True:
            self.ui.clear_screen()
            self.ui.print_banner()
            console.print(Panel("[bold cyan]🍪 YOUTUBE COOKIE SETTINGS[/bold cyan]", border_style="cyan"))
            
            # Display current settings
            use_cookies = self.config.config.get("use_cookies", False)
            cookies_file = self.config.config.get("cookies_file", "")
            browser = self.config.config.get("browser_cookies", "chrome")
            
            settings_table = Table(box=box.SIMPLE, border_style="dim")
            settings_table.add_column("Setting", style="bold yellow")
            settings_table.add_column("Value", style="white")
            
            settings_table.add_row("Enable Cookies", "✅ Yes" if use_cookies else "❌ No")
            settings_table.add_row("Cookie Source", "Browser" if not cookies_file else "File")
            settings_table.add_row("Browser", browser if not cookies_file else "N/A")
            settings_table.add_row("Cookie File", cookies_file if cookies_file else "Not set")
            
            console.print(settings_table)
            console.print()
            
            console.print("[bold]Options:[/bold]")
            console.print("  1. Enable/Disable cookies")
            console.print("  2. Select browser for cookies")
            console.print("  3. Set custom cookies file")
            console.print("  4. Show setup guide")
            console.print("  5. Test connection")
            console.print("  6. Back to main menu")
            
            choice = Prompt.ask("\n  [bold yellow]Option[/bold yellow]", choices=["1", "2", "3", "4", "5", "6"])
            
            if choice == "1":
                current = self.config.config.get("use_cookies", False)
                new_value = Confirm.ask("  Enable cookie authentication?", default=current)
                self.config.config["use_cookies"] = new_value
                self.config.save()
                
                # Reinitialize YouTube extractor with new settings
                self.youtube = YouTubeExtractor(self.config)
                
                console.print(f"\n[green]✓ Cookies {'enabled' if new_value else 'disabled'}[/green]")
                time.sleep(1)
            
            elif choice == "2":
                console.print("\n[dim]Supported browsers: chrome, firefox, brave, edge, safari[/dim]")
                browser = Prompt.ask("  Browser name", default=self.config.config.get("browser_cookies", "chrome"))
                self.config.config["browser_cookies"] = browser.lower()
                self.config.config["cookies_file"] = ""  # Clear file setting
                self.config.save()
                
                self.youtube = YouTubeExtractor(self.config)
                
                console.print(f"\n[green]✓ Browser set to: {browser}[/green]")
                time.sleep(1)
            
            elif choice == "3":
                console.print("\n[dim]Export cookies using browser extension and provide the file path[/dim]")
                file_path = Prompt.ask("  Cookies file path", default=self.config.config.get("cookies_file", ""))
                
                if file_path and Path(file_path).exists():
                    self.config.config["cookies_file"] = file_path
                    self.config.save()
                    
                    self.youtube = YouTubeExtractor(self.config)
                    
                    console.print(f"\n[green]✓ Cookies file set: {file_path}[/green]")
                else:
                    console.print(f"\n[red]❌ File not found: {file_path}[/red]")
                time.sleep(1)
            
            elif choice == "4":
                self.ui.show_cookie_guide()
            
            elif choice == "5":
                console.print("\n[dim]Testing YouTube connection...[/dim]")
                test_url = "https://www.youtube.com/watch?v=jNQXAC9IVRw"  # First YouTube video
                
                try:
                    self.youtube = YouTubeExtractor(self.config)
                    info = self.youtube.extract_info(test_url)
                    
                    if info:
                        console.print(f"\n[bold green]✅ Connection successful![/bold green]")
                        console.print(f"   Video: {info.title[:50]}")
                    else:
                        console.print(f"\n[bold red]❌ Connection failed. Check your cookie settings.[/bold red]")
                except Exception as e:
                    console.print(f"\n[bold red]❌ Error: {str(e)[:100]}[/bold red]")
                
                time.sleep(3)
            
            elif choice == "6":
                # Reinitialize YouTube extractor before leaving
                self.youtube = YouTubeExtractor(self.config)
                break
    
    def preferences(self):
        """Application preferences."""
        while True:
            self.ui.clear_screen()
            self.ui.print_banner()
            console.print(Panel("[bold cyan]⚙️ PREFERENCES[/bold cyan]", border_style="cyan"))
            
            # Display current settings
            settings_table = Table(box=box.SIMPLE, border_style="dim")
            settings_table.add_column("Setting", style="bold yellow")
            settings_table.add_column("Value", style="white")
            
            settings_table.add_row("Output Directory", self.config.config.get("output_dir", str(DEFAULT_OUTPUT_DIR)))
            settings_table.add_row("Auto-download Clips", "✅ Yes" if self.config.config.get("auto_download", True) else "❌ No")
            settings_table.add_row("Concurrent Downloads", str(self.config.config.get("max_concurrent_downloads", 3)))
            settings_table.add_row("Request Delay (seconds)", str(self.config.config.get("delay_between_requests", 5)))
            
            console.print(settings_table)
            console.print()
            
            console.print("[bold]Options:[/bold]")
            console.print("  1. Change output directory")
            console.print("  2. Toggle auto-download")
            console.print("  3. Set concurrent downloads")
            console.print("  4. Set request delay (avoid bot detection)")
            console.print("  5. Back to main menu")
            
            choice = Prompt.ask("\n  [bold yellow]Option[/bold yellow]", choices=["1", "2", "3", "4", "5"])
            
            if choice == "1":
                new_dir = Prompt.ask("  Output directory", default=self.config.config.get("output_dir", str(DEFAULT_OUTPUT_DIR)))
                self.config.config["output_dir"] = new_dir
                self.config.save()
                console.print(f"\n[green]✓ Output directory updated: {new_dir}[/green]")
                time.sleep(1)
            
            elif choice == "2":
                current = self.config.config.get("auto_download", True)
                new_value = Confirm.ask("  Auto-download clips?", default=current)
                self.config.config["auto_download"] = new_value
                self.config.save()
                console.print(f"\n[green]✓ Auto-download set to: {new_value}[/green]")
                time.sleep(1)
            
            elif choice == "3":
                current = self.config.config.get("max_concurrent_downloads", 3)
                new_value = IntPrompt.ask("  Concurrent downloads (1-5)", default=current)
                new_value = max(1, min(5, new_value))
                self.config.config["max_concurrent_downloads"] = new_value
                self.config.save()
                console.print(f"\n[green]✓ Concurrent downloads set to: {new_value}[/green]")
                time.sleep(1)
            
            elif choice == "4":
                current = self.config.config.get("delay_between_requests", 5)
                new_value = IntPrompt.ask("  Delay between requests (seconds, 2-15)", default=current)
                new_value = max(2, min(15, new_value))
                self.config.config["delay_between_requests"] = new_value
                self.config.save()
                console.print(f"\n[green]✓ Request delay set to: {new_value} seconds[/green]")
                time.sleep(1)
            
            elif choice == "5":
                break

# ──────────────────────────────────────────────────────────────────────────────
# Entry Point
# ──────────────────────────────────────────────────────────────────────────────

def main():
    """Application entry point."""
    try:
        app = YouTubeShortsPro()
        app.run()
    except KeyboardInterrupt:
        console.print("\n\n[bold yellow]⚠️ Interrupted by user[/bold yellow]")
        sys.exit(0)
    except Exception as e:
        logger.exception("Fatal error")
        console.print(f"\n[bold red]❌ Fatal error: {e}[/bold red]")
        console.print("[dim]Check the log file for details.[/dim]")
        sys.exit(1)

if __name__ == "__main__":
    main()