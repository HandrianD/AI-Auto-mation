import os
import json
import uuid
import asyncio
import logging
from pathlib import Path
import webvtt
import yt_dlp

OUTPUT_DIR = Path("outputs")
OUTPUT_DIR.mkdir(exist_ok=True)

def translate_text(text: str, target_lang: str = "en") -> str:
    """Translates text in chunks to target language using Google's free translation service."""
    if not text:
        return text
    try:
        import requests
        # Split text into chunks of 3000 characters to avoid URL length limits
        chunk_size = 3000
        chunks = [text[i:i+chunk_size] for i in range(0, len(text), chunk_size)]
        translated_chunks = []
        
        for chunk in chunks:
            url = "https://translate.googleapis.com/translate_a/single"
            params = {
                "client": "gtx",
                "sl": "auto",
                "tl": target_lang,
                "dt": "t",
                "q": chunk
            }
            r = requests.get(url, params=params, timeout=10)
            if r.status_code == 200:
                parts = r.json()[0]
                translated_chunk = "".join([part[0] for part in parts if part and part[0]])
                translated_chunks.append(translated_chunk)
            else:
                # Fallback to original chunk if translation fails
                translated_chunks.append(chunk)
                
        return "".join(translated_chunks)
    except Exception as e:
        logging.warning(f"Translation failed: {e}")
        return text

def fetch_video_metadata(url: str) -> dict:
    """
    Extracts YouTube auto-subtitles using youtube_transcript_api and video metadata via yt-dlp.
    Returns the transcript as a continuous string with timestamps.
    """
    from youtube_transcript_api import YouTubeTranscriptApi
    from urllib.parse import urlparse, parse_qs
    
    # Extract Video ID
    video_id = None
    parsed = urlparse(url)
    if "youtu.be" in parsed.netloc:
        video_id = parsed.path.lstrip('/')
    elif "youtube.com" in parsed.netloc:
        qs = parse_qs(parsed.query)
        video_id = qs.get("v", [None])[0]
        
    if not video_id:
        return {"error": "Invalid YouTube URL provided."}
        
    # Get Metadata (Title only, no subs) to keep yt-dlp request light
    ydl_opts = {
        'skip_download': True,
        'quiet': True,
        'no_warnings': True,
        'extract_flat': True,
        'cookiesfrombrowser': ('chrome',) # Bypass bot protection using local Chrome cookies
    }
    
    title = "Unknown Video Title"
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            title = info.get('title', title)
    except Exception as e:
        pass # Ignore metadata errors, transcript is more important
        
    # Fetch transcript using the dedicated API (bypasses 429s, supports all languages)
    transcript = ""
    try:
        from curl_cffi import requests as curl_requests
        # Create a session that impersonates Chrome to bypass TLS fingerprinting blocks (HTTP 429)
        session = curl_requests.Session(impersonate="chrome110")
        session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        })
        
        # Load Netscape cookies file into curl_cffi session to bypass IP blocks under logged-in sessions
        import config
        cookies_txt_path = config.BASE_DIR / "user_profiles/youtube_cookies.txt"
        if cookies_txt_path.exists():
            try:
                with open(cookies_txt_path, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.startswith("#") or not line.strip():
                            continue
                        parts = line.strip().split("\t")
                        if len(parts) >= 7:
                            domain, _, path, secure, _, name, value = parts[:7]
                            session.cookies.set(name, value, domain=domain, path=path)
            except Exception as cookie_err:
                logging.warning(f"Could not load youtube_cookies.txt into curl_cffi session: {cookie_err}")
        
        api = YouTubeTranscriptApi(http_client=session)
        transcript_list = api.list(video_id)
        
        # Grab the first available transcript (any language)
        first_transcript = next(iter(transcript_list))
        original_lang = first_transcript.language_code
        
        # Fetch original language subtitles directly (never triggers translation 429!)
        subs = first_transcript.fetch()
        
        for cap in subs:
            if isinstance(cap, dict):
                start_ts = cap.get('start', 0.0)
                text = cap.get('text', '').replace('\n', ' ')
            else:
                start_ts = getattr(cap, 'start', 0.0)
                text = getattr(cap, 'text', '').replace('\n', ' ')
            # Format as [00:00:00.000]
            h = int(start_ts // 3600)
            m = int((start_ts % 3600) // 60)
            s = start_ts % 60
            formatted_ts = f"[{h:02d}:{m:02d}:{s:06.3f}]"
            transcript += f"{formatted_ts} {text} "
            
        # Translate to English if original language wasn't English
        if original_lang not in ['en', 'en-US', 'en-GB'] and transcript:
            logging.info(f"Translating transcript from '{original_lang}' to English...")
            transcript = translate_text(transcript, "en")
            
    except Exception as api_err:
        logging.warning(f"YouTubeTranscriptApi failed (falling back to yt-dlp): {api_err}")
        # Fallback: Download subtitles using yt-dlp
        import config
        cookies_txt_path = config.BASE_DIR / "user_profiles/youtube_cookies.txt"
        profile_path = config.BASE_DIR / "user_profiles/youtube"
        
        ydl_opts = {
            'skip_download': True,
            'quiet': True,
            'no_warnings': True,
            'writesubtitles': True,
            'writeautomaticsub': True,
            'subtitleslangs': ['en', 'id', 'all'],  # English, Indonesian, or any other language available
            'outtmpl': str(OUTPUT_DIR / f'subs_{video_id}'),
        }
        
        # Use unencrypted cookie file first (bypasses locks completely)
        if cookies_txt_path.exists():
            ydl_opts['cookiefile'] = str(cookies_txt_path)
        else:
            # Fallback to browser profile copying
            cookies_opt = None
            if (profile_path / "Default").exists() or (profile_path / "Local State").exists():
                cookies_opt = ('chromium', str(profile_path))
            else:
                cookies_opt = ('chrome',)
            if cookies_opt:
                ydl_opts['cookiesfrombrowser'] = cookies_opt
            
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
                
            # Look for downloaded subtitle files
            vtt_files = list(OUTPUT_DIR.glob(f"subs_{video_id}.*.vtt"))
            if vtt_files:
                vtt_file = vtt_files[0]
                vtt_transcript = ""
                for cap in webvtt.read(str(vtt_file)):
                    start_ts = cap.start
                    text = cap.text.replace('\n', ' ').strip()
                    if text:
                        vtt_transcript += f"[{start_ts}] {text} "
                
                # Cleanup
                for f in vtt_files:
                    try:
                        os.remove(f)
                    except Exception:
                        pass
                        
                if vtt_transcript:
                    transcript = vtt_transcript
                    
        except Exception as dl_err:
            pass # If both fail, we will check if we have transcript below or return error
            
    if not transcript:
        return {"error": "Failed to fetch subtitles (this video might not have English or Indonesian CCs, or the YouTube IP is temporarily rate-limited). Please try connecting your account or try a different video URL."}
        
    return {
        "title": title,
        "transcript": transcript,
        "video_id": video_id,
        "url": url
    }

async def analyze_viral_moments_with_llm(transcript_text: str) -> list:
    """
    Uses Ollama to find the 3 most viral moments in the transcript.
    """
    import config
    import aiohttp
    
    ollama_url = config.OLLAMA_HOST  # e.g. "http://localhost:11434"
    ollama_model = config.OLLAMA_MODEL  # e.g. "llama3:8b"
    
    # Truncate transcript if too long for local LLM context (keep first 8000 chars approx)
    if len(transcript_text) > 8000:
        transcript_text = transcript_text[:8000] + "..."

    prompt = f"""
    You are an expert TikTok/YouTube Shorts video editor. 
    Analyze the following video transcript which contains timestamps.
    Find the 3 most engaging, viral, or interesting standalone topics/moments.
    Each clip should be around 30 to 60 seconds long.
    
    Transcript:
    {transcript_text}
    
    You MUST respond with a JSON object containing a "clips" key with an array of EXACTLY 3 clip objects.
    Each clip object must have these exact fields:
    - start_time: timestamp string like "00:01:20.000"
    - end_time: timestamp string like "00:02:10.000"  
    - title: a short catchy clip title
    - summary: one sentence explaining why it is viral
    - viral_score: a score like "95/100"
    
    Example format:
    {{
      "clips": [
        {{
          "start_time": "00:01:20.000",
          "end_time": "00:02:10.000",
          "title": "Short catchy title",
          "summary": "1 sentence explaining why it's viral",
          "viral_score": "95/100"
        }},
        {{
          "start_time": "00:03:00.000",
          "end_time": "00:03:45.000",
          "title": "Another catchy title",
          "summary": "1 sentence explaining why it's viral",
          "viral_score": "88/100"
        }},
        {{
          "start_time": "00:05:10.000",
          "end_time": "00:06:00.000",
          "title": "Third catchy title",
          "summary": "1 sentence explaining why it's viral",
          "viral_score": "82/100"
        }}
      ]
    }}
    """
    
    payload = {
        "model": ollama_model,
        "prompt": prompt,
        "stream": False,
        "format": "json"
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(f"{ollama_url}/api/generate", json=payload) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    response_text = data.get("response", "[]")
                    try:
                        parsed = json.loads(response_text)
                    except json.JSONDecodeError:
                        return [{"error": f"Ollama returned invalid JSON: {response_text[:200]}"}]
                    
                    # Ollama with format:json returns a JSON object, never a bare array
                    if isinstance(parsed, list):
                        return parsed
                    elif isinstance(parsed, dict):
                        # Priority: extract the "clips" key (matches our new prompt format)
                        if "clips" in parsed and isinstance(parsed["clips"], list):
                            return parsed["clips"]
                        # Fallback: look for any list value inside the dict
                        for v in parsed.values():
                            if isinstance(v, list):
                                return v
                        # If it has clip-like keys directly, it's a single clip object
                        if "start_time" in parsed:
                            return [parsed]
                        return [{"error": f"Ollama returned unexpected dict: {str(parsed)[:200]}"}]
                    else:
                        return [{"error": f"Ollama returned unexpected type: {type(parsed).__name__}"}]
                else:
                    return [{"error": f"Ollama returned {resp.status}"}]
    except Exception as e:
        return [{"error": f"Failed to connect to Ollama: {str(e)}"}]


def smart_crop_video(video_url: str, start_time: str, end_time: str, output_name: str, aspect_ratio: str = "9:16", progress_callback=None):
    """
    Downloads the specific segment of the video and crops it to the target aspect ratio.
    """
    # Convert timestamps to seconds for yt-dlp download sections
    def ts_to_sec(ts):
        parts = ts.split(':')
        if len(parts) == 3:
            h, m, s = parts
            return int(h)*3600 + int(m)*60 + float(s)
        elif len(parts) == 2:
            m, s = parts
            return int(m)*60 + float(s)
        return float(ts)
        
    start_sec = ts_to_sec(start_time)
    end_sec = ts_to_sec(end_time)
    
    # Download the horizontal segment first
    temp_download = OUTPUT_DIR / f"temp_{output_name}"
    ffmpeg_path = str((Path(__file__).resolve().parent.parent / "bin").absolute())
    
    # yt-dlp's download_ranges feature ignores ffmpeg_location and strictly checks PATH
    if ffmpeg_path not in os.environ["PATH"]:
        os.environ["PATH"] = ffmpeg_path + os.pathsep + os.environ["PATH"]

    ydl_opts = {
        'format': 'bestvideo[height<=1080]+bestaudio/best',
        'outtmpl': str(temp_download),
        'download_ranges': yt_dlp.utils.download_range_func(None, [(start_sec, end_sec)]),
        'force_keyframes_at_cuts': True,
        'ffmpeg_location': ffmpeg_path
    }
    
    if progress_callback:
        progress_callback("Progress: 5% (Downloading raw video segment via ffmpeg...)")
        
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([video_url])
        
    if progress_callback:
        progress_callback("Progress: 15% (Download complete, preparing smart crop...)")
        
    # Crop to 9:16 using MoviePy (Center Crop)
    from moviepy.editor import VideoFileClip
    
    try:
        clip = VideoFileClip(str(temp_download))
        # Calculate dimensions based on aspect ratio
        if aspect_ratio == "16:9":
            # Original video is usually 16:9, but if it's wider or taller, we crop to 16:9
            target_width = clip.h * (16 / 9)
        elif aspect_ratio == "1:1":
            target_width = clip.h
        else: # 9:16 (Vertical)
            target_width = clip.h * (9 / 16)
            
        x_center = clip.w / 2
        x1 = max(0, x_center - (target_width / 2))
        x2 = min(clip.w, x_center + (target_width / 2))
        
        cropped_clip = clip.crop(x1=x1, y1=0, x2=x2, y2=clip.h)
        final_out = OUTPUT_DIR / output_name
        
        
        from proglog import ProgressBarLogger
        class MyBarLogger(ProgressBarLogger):
            def bars_callback(self, bar, attr, value, old_value=None):
                if progress_callback and self.bars and bar in self.bars:
                    t = self.bars[bar]['total']
                    if t > 0:
                        # Map moviepy rendering (0-100) to the remaining 15-95% phase
                        pct = 15 + int((value / t) * 80)
                        if pct % 5 == 0 and value != old_value:
                            progress_callback(f"Progress: {pct}% (Applying smart aspect ratio...)")
                            
        logger = MyBarLogger()
        
        cropped_clip.write_videofile(
            str(final_out), 
            codec="libx264", 
            audio_codec="aac",
            threads=4,
            preset="fast",
            logger=logger
        )
        
        if progress_callback:
            progress_callback("Progress: 100% (Render complete!)")
            
        clip.close()
        
        # Cleanup temp
        if temp_download.exists():
            os.remove(str(temp_download))
            
    except Exception as e:
        print(f"Error cropping: {e}")
        # Fallback to uncropped
        if temp_download.exists():
            os.rename(str(temp_download), str(OUTPUT_DIR / output_name))
            
    return str(OUTPUT_DIR / output_name)
