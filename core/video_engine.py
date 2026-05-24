import os
import random
import logging
from pathlib import Path
from typing import Dict, Any, List
from PIL import Image, ImageDraw, ImageFont

# Monkeypatch PIL.Image.ANTIALIAS for compatibility with modern Pillow (10.0.0+) inside MoviePy
if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.LANCZOS

import cv2
import math
import numpy as np
from moviepy.editor import (
    ImageClip, AudioFileClip, concatenate_videoclips, 
    CompositeVideoClip, VideoFileClip
)
from moviepy.audio.fx.volumex import volumex
from moviepy.audio.fx.audio_loop import audio_loop
import config

try:
    from core.product_gen import remove_background
except ImportError:
    remove_background = None

try:
    from core.depth_engine import get_depth_map
except ImportError:
    get_depth_map = None

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

def get_system_font(font_size: int = 50) -> ImageFont.FreeTypeFont:
    """
    Tries to load a standard high-visibility sans-serif font from Windows directories.
    Falls back to basic default font if not found.
    """
    paths = [
        "C:\\Windows\\Fonts\\Montserrat-Bold.ttf",
        "C:\\Windows\\Fonts\\Impact.ttf",
        "C:\\Windows\\Fonts\\Arial.ttf",
        "C:\\Windows\\Fonts\\arialbd.ttf"
    ]
    for p in paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, font_size)
            except Exception:
                continue
    return ImageFont.load_default()

def draw_subtitle_on_frame(np_frame: np.ndarray, text: str, highlight_word: str = "", active_color: str = "#FFE600", font_size: int = 48, aspect_ratio: str = "9:16", caption_preset: str = "classic") -> np.ndarray:
    """
    Direct PIL frame renderer. Draws vertical, high-impact outline subtitles with CapCut-style presets.
    Ensures zero dependency on external ImageMagick binaries.
    """
    img = Image.fromarray(np_frame)
    draw = ImageDraw.Draw(img)
    w, h = img.size
    
    # Scale up font size dynamically for high legibility since we display in short chunks
    font_size = int(font_size * 1.45)
    font = get_system_font(font_size)
    
    # Clean and split words
    words = text.strip().split()
    if not words:
        return np_frame
        
    # Group words into segments (each segment represents a subtitle chunk shown on screen at one time)
    max_segment_words = 5
    segments = []
    current_seg = []
    for word in words:
        current_seg.append(word)
        if len(current_seg) >= max_segment_words:
            segments.append(current_seg)
            current_seg = []
    if current_seg:
        segments.append(current_seg)

    # Find the active segment based on highlight_word
    active_segment_idx = 0
    if highlight_word:
        hl_clean = highlight_word.lower().strip(".,!?;:\"'")
        for idx, seg in enumerate(segments):
            seg_clean = [w.lower().strip(".,!?;:\"'") for w in seg]
            if hl_clean in seg_clean:
                active_segment_idx = idx
                break
                
    active_words = segments[active_segment_idx]
        
    # Configure subtitle metrics by aspect ratio
    if aspect_ratio == "16:9":
        max_words_per_line = 6
        y_height_pct = 0.80
    elif aspect_ratio == "1:1":
        max_words_per_line = 4
        y_height_pct = 0.70
    else:  # Default / 9:16
        max_words_per_line = 3
        y_height_pct = 0.62  # Position slightly higher, more centered as requested
        
    # Group words into short readable blocks based on aspect ratio
    lines = []
    current_line = []
    for word in active_words:
        current_line.append(word)
        if len(current_line) >= max_words_per_line:
            lines.append(" ".join(current_line))
            current_line = []
    if current_line:
        lines.append(" ".join(current_line))
        
    # Compute full block height and width
    line_spacing = 8
    total_height = 0
    line_dimensions = []
    max_line_width = 0
    
    # Resolve highlight cleaning
    hl_clean = highlight_word.lower().strip(".,!?;:\"'") if highlight_word else ""
    
    for line in lines:
        line_words = line.split()
        # Measure line width dynamically, accounting for active zoom pop
        line_w = 0
        line_h = 0
        for word in line_words:
            word_clean = word.lower().strip(".,!?;:\"'")
            is_active = word_clean == hl_clean
            f = get_system_font(int(font_size * 1.25)) if (is_active and caption_preset == "pop") else font
            bbox = draw.textbbox((0, 0), word, font=f)
            line_w += (bbox[2] - bbox[0])
            word_h = bbox[3] - bbox[1]
            if word_h > line_h:
                line_h = word_h
                
        space_bbox = draw.textbbox((0, 0), " ", font=font)
        space_w = space_bbox[2] - space_bbox[0]
        line_w += space_w * (len(line_words) - 1)
        
        line_dimensions.append((line_w, line_h))
        total_height += line_h + line_spacing
        if line_w > max_line_width:
            max_line_width = line_w
            
    total_height -= line_spacing
    y_start = int(h * y_height_pct)
    current_y = y_start - (total_height // 2)
    
    # Apply Retro Box Background if selected (Translucent rounded background)
    if caption_preset == "box":
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        overlay_draw = ImageDraw.Draw(overlay)
        x1 = (w - max_line_width) // 2 - 24
        x2 = (w + max_line_width) // 2 + 24
        y1 = current_y - 20
        y2 = current_y + total_height + 16
        overlay_draw.rounded_rectangle([x1, y1, x2, y2], radius=15, fill=(0, 0, 0, 140))
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(img)
        
    # Start drawing each line
    for idx, line in enumerate(lines):
        line_w, line_h = line_dimensions[idx]
        x = (w - line_w) // 2
        line_words = line.split()
        
        outline_thickness = 4
        outline_color = (0, 0, 0)
        
        # Preset Glow: Draw neon glow outlines behind standard text
        if caption_preset == "glow":
            try:
                rgb_glow = tuple(int(active_color.lstrip('#')[i:i+2], 16) for i in (0, 2, 4))
            except Exception:
                rgb_glow = (255, 230, 0) # Fallback yellow glow
                
            overlay_glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
            glow_draw = ImageDraw.Draw(overlay_glow)
            
            # Layer glow offsets
            for thickness in [10, 8, 6]:
                # Dynamic alpha fading
                alpha = int(70 / (thickness - 4))
                glow_color = rgb_glow + (alpha,)
                
                # Draw outer glow
                for adj_x in range(-thickness, thickness + 1):
                    for adj_y in range(-thickness, thickness + 1):
                        if adj_x**2 + adj_y**2 <= thickness**2:
                            glow_draw.text((x + adj_x, current_y + adj_y), line, font=font, fill=glow_color, align="center")
            img = Image.alpha_composite(img.convert("RGBA"), overlay_glow).convert("RGB")
            draw = ImageDraw.Draw(img)
            
        # Draw words sequentially
        cursor_x = x
        space_bbox = draw.textbbox((0, 0), " ", font=font)
        space_w = space_bbox[2] - space_bbox[0]
        
        for word in line_words:
            word_clean = word.lower().strip(".,!?;:\"'")
            is_active = word_clean == hl_clean
            
            # Active word color and pop calculations
            if is_active:
                fill_color = active_color
                active_font = get_system_font(int(font_size * 1.25)) if caption_preset == "pop" else font
                y_offset = -6 if caption_preset == "pop" else 0
            else:
                fill_color = (255, 255, 255)
                active_font = font
                y_offset = 0
                
            # Draw standard black outline
            for adj_x in range(-outline_thickness, outline_thickness + 1):
                for adj_y in range(-outline_thickness, outline_thickness + 1):
                    if adj_x**2 + adj_y**2 <= outline_thickness**2:
                        draw.text((cursor_x + adj_x, current_y + adj_y + y_offset), word, font=active_font, fill=outline_color)
                        
            # Draw primary fill text
            draw.text((cursor_x, current_y + y_offset), word, font=active_font, fill=fill_color)
            
            word_bbox = draw.textbbox((0, 0), word, font=active_font)
            cursor_x += (word_bbox[2] - word_bbox[0]) + space_w
            
        current_y += line_h + line_spacing
        
    return np.array(img)

def apply_ken_burns(clip: ImageClip, duration: float, motion_type: str = "Zoom In") -> ImageClip:
    """
    Applies mathematical scaling and position transitions over time in MoviePy.
    Creates cinematic motion effects without rendering separate video frames.
    """
    if motion_type == "Zoom In":
        # Slow, premium zoom-in from 100% to 112%
        return clip.resize(lambda t: 1.0 + 0.12 * (t / duration))
    elif motion_type == "Zoom Out":
        # Smooth zoom-out from 112% to 100%
        return clip.resize(lambda t: 1.12 - 0.12 * (t / duration))
    elif motion_type == "Pan Left":
        # Dynamic crop-pan left to right (we enlarge slightly and slide X position)
        zoom_clip = clip.resize(1.15)
        return zoom_clip.set_position(lambda t: (int(-100 * (1 - (t / duration))), 'center'))
    elif motion_type == "Pan Right":
        # Dynamic crop-pan right to left
        zoom_clip = clip.resize(1.15)
        return zoom_clip.set_position(lambda t: (int(-100 * (t / duration)), 'center'))
    
    # Static fallback
    return clip

def apply_3d_depth_parallax(clip: ImageClip, duration: float, depth_path: str, intensity: float = 0.8) -> ImageClip:
    """
    Performs dynamic 3D camera pan / perspective warping by remapping pixels 
    according to their depth intensity values. Runs in under 1ms per frame using OpenCV.
    """
    try:
        depth_arr = cv2.imread(str(depth_path), cv2.IMREAD_GRAYSCALE)
        if depth_arr is None:
            logging.warning("Depth map is empty, skipping 3D parallax.")
            return clip
            
        def warp_image_by_depth(img_np: np.ndarray, depth_map: np.ndarray, shift_x: float, shift_y: float) -> np.ndarray:
            h, w = img_np.shape[:2]
            
            # Auto-resize depth map to match current canvas frames
            if depth_map.shape[:2] != (h, w):
                depth_map = cv2.resize(depth_map, (w, h), interpolation=cv2.INTER_LINEAR)
                
            ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
            depth_norm = depth_map.astype(np.float32) / 255.0
            
            map_x = xs + (shift_x * depth_norm)
            map_y = ys + (shift_y * depth_norm)
            
            # Map coordinates with bilinear interpolation
            return cv2.remap(img_np, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            
        def parallax_filter(get_frame, t):
            frame = get_frame(t)
            pct = t / duration
            
            # Horizontal pan from -15px to +15px, tiny organic vertical pan
            shift_x = intensity * 18.0 * (pct - 0.5)
            shift_y = intensity * 4.0 * (pct - 0.5)
            
            return warp_image_by_depth(frame, depth_arr, shift_x, shift_y)
            
        return clip.fl(parallax_filter)
    except Exception as e:
        logging.error(f"Failed to compile 3D depth parallax filter: {e}")
        return clip

def apply_layered_subject_animation(
    bg_img_path: str,
    subject_img_path: str,
    duration: float,
    preset: str,
    speed: float = 1.0,
    canvas_width: int = 1080,
    canvas_height: int = 1920
) -> ImageClip:
    """
    Creates a dual-layer animation composition where the background slides slowly,
    and the isolated subject scales/floating in the foreground cleanly.
    """
    try:
        # 1. Background layer (apply cinematic blur to hide the duplicate 'ghost' subject)
        from PIL import ImageFilter
        bg_pil = Image.open(str(bg_img_path)).convert("RGB")
        bg_blurred = bg_pil.filter(ImageFilter.GaussianBlur(radius=20))
        bg_np = np.array(bg_blurred)
        
        bg_clip = ImageClip(bg_np).set_duration(duration)
        bg_clip = bg_clip.resize(newsize=(canvas_width, canvas_height))
        # Slow organic zoom on the background
        bg_clip = apply_ken_burns(bg_clip, duration, "Zoom In")
        
        # 2. Transparent subject layer
        subject_pil = Image.open(str(subject_img_path)).convert("RGBA")
        subject_np = np.array(subject_pil)
        
        # preserves alpha transparency natively in MoviePy
        subject_clip = ImageClip(subject_np, ismask=False).set_duration(duration)
        subject_clip = subject_clip.resize(newsize=(canvas_width, canvas_height))
        
        # Apply specialized motion presets
        if preset == "Breathing":
            # Gentle pulsing from 100% to 103%
            subject_clip = subject_clip.resize(lambda t: 1.0 + 0.03 * math.sin(t * math.pi * 2.0 * 0.5 * speed))
        elif preset == "Floating":
            # Gentle bobbing up and down by 20px
            bob_amp = int(canvas_height * 0.015)
            subject_clip = subject_clip.set_position(
                lambda t: ('center', int(bob_amp * math.sin(t * math.pi * 2.0 * 0.45 * speed)))
            )
        elif preset == "Slide":
            # Sideways dramatic panning
            subject_clip = subject_clip.set_position(
                lambda t: (int(canvas_width * 0.035 * (t / duration - 0.5)), 'center')
            )
            
        # Composite subject directly on top of background
        animated_clip = CompositeVideoClip([bg_clip, subject_clip], size=(canvas_width, canvas_height))
        return animated_clip
    except Exception as e:
        logging.error(f"Failed to assemble dual-layer animation: {e}")
        # Static fallback
        fallback = ImageClip(str(bg_img_path)).set_duration(duration).resize(newsize=(canvas_width, canvas_height))
        return fallback

def compile_video(
    script_data: Dict[str, Any],
    images_dir: Path,
    audio_dir: Path,
    output_filepath: str,
    bg_music_path: str = None,
    ducking_db: float = -18.0,
    motion_style: str = "Zoom In",
    highlight_color: str = "#FFE600",
    font_size: int = 50,
    aspect_ratio: str = "9:16",
    subject_animation: str = "None",
    enable_3d_parallax: bool = False,
    animation_speed: float = 1.0,
    parallax_intensity: float = 0.8,
    caption_preset: str = "classic"
) -> bool:
    """
    Fuses images, speech clips, dynamic transitions, ducked music, and subtitles 
    into a gorgeous, highly optimized vertical short file.
    """
    logging.info("Starting Video Assembly Pipeline...")
    scene_clips = []
    
    scenes = script_data.get("scenes", [])
    
    try:
        for idx, scene in enumerate(scenes):
            scene_idx = idx + 1
            image_file = images_dir / f"scene_{scene_idx}.png"
            audio_file = audio_dir / f"scene_{scene_idx}.wav"
            
            if not image_file.exists() or not audio_file.exists():
                logging.error(f"Missing assets for Scene {scene_idx}: Image: {image_file.exists()}, Audio: {audio_file.exists()}")
                continue
                
            # Load voiceover audio clip
            voice_clip = AudioFileClip(str(audio_file))
            duration = voice_clip.duration
            
            # Configure canvas size based on aspect ratio
            if aspect_ratio == "16:9":
                canvas_width = 1920
                canvas_height = 1080
            elif aspect_ratio == "1:1":
                canvas_width = 1080
                canvas_height = 1080
            else:  # Default / 9:16
                canvas_width = 1080
                canvas_height = 1920
            
            # Choose dynamic visual animation logic
            if subject_animation != "None" and remove_background is not None:
                subject_img = images_dir / f"scene_{scene_idx}_subject.png"
                if not subject_img.exists():
                    logging.info(f"Isolating foreground subject for Scene {scene_idx} using CPU background removal...")
                    try:
                        subject_pil = remove_background(str(image_file))
                        subject_pil.save(subject_img)
                    except Exception as e:
                        logging.error(f"Failed to isolate subject for scene {scene_idx}: {e}")
                
                if subject_img.exists():
                    logging.info(f"Applying dynamic layered subject animation '{subject_animation}'...")
                    animated_clip = apply_layered_subject_animation(
                        bg_img_path=str(image_file),
                        subject_img_path=str(subject_img),
                        duration=duration,
                        preset=subject_animation,
                        speed=animation_speed,
                        canvas_width=canvas_width,
                        canvas_height=canvas_height
                    )
                else:
                    img_clip = ImageClip(str(image_file)).set_duration(duration)
                    img_clip = img_clip.resize(newsize=(canvas_width, canvas_height))
                    animated_clip = apply_ken_burns(img_clip, duration, motion_style)
            else:
                img_clip = ImageClip(str(image_file)).set_duration(duration)
                img_clip = img_clip.resize(newsize=(canvas_width, canvas_height))
                
                # Check if 3D Depth Parallax is enabled
                if enable_3d_parallax and get_depth_map is not None:
                    depth_path = images_dir / f"scene_{scene_idx}_depth.png"
                    if not depth_path.exists():
                        logging.info(f"Generating local 3D depth estimation map for Scene {scene_idx}...")
                        try:
                            get_depth_map(str(image_file), str(depth_path))
                        except Exception as e:
                            logging.error(f"Failed to estimate depth map for scene {scene_idx}: {e}")
                        
                    if depth_path.exists():
                        logging.info("Applying dynamic 3D depth-warped parallax filter...")
                        animated_clip = apply_3d_depth_parallax(
                            clip=img_clip, 
                            duration=duration, 
                            depth_path=str(depth_path), 
                            intensity=parallax_intensity
                        )
                    else:
                        animated_clip = apply_ken_burns(img_clip, duration, motion_style)
                else:
                    animated_clip = apply_ken_burns(img_clip, duration, motion_style)
            
            # Attach audio segment to this video segment
            animated_clip = animated_clip.set_audio(voice_clip)
            
            # Set up dynamic subtitle animation:
            # We split narration text and map each word sequentially over the duration of the clip
            narration_text = scene.get("narration", "")
            words = narration_text.split()
            num_words = len(words)
            
            def make_subtitle_filter(text_str, words_list):
                def frame_filter(get_frame, t):
                    frame = get_frame(t)
                    # Find which word is currently spoken based on time fraction
                    active_idx = int((t / duration) * len(words_list))
                    active_idx = min(active_idx, len(words_list) - 1)
                    active_word = words_list[active_idx] if words_list else ""
                    
                    return draw_subtitle_on_frame(
                        frame, 
                        text_str, 
                        highlight_word=active_word, 
                        active_color=highlight_color,
                        font_size=font_size,
                        aspect_ratio=aspect_ratio,
                        caption_preset=caption_preset
                    )
                return frame_filter
            
            # Apply dynamic frame filter
            annotated_clip = animated_clip.fl(make_subtitle_filter(narration_text, words))
            scene_clips.append(annotated_clip)
            
        if not scene_clips:
            raise ValueError("No valid scene clips were generated. Check your paths and input assets.")
            
        # Stitch all scenes sequentially
        logging.info("Stitching scenes sequentially...")
        final_video = concatenate_videoclips(scene_clips, method="compose")
        total_duration = final_video.duration
        
        # Compile final audio tracks
        final_audio = final_video.audio
        
        # Apply background music integration & ducking if requested
        if bg_music_path and os.path.exists(bg_music_path):
            logging.info(f"Mixing background music loop: {bg_music_path} with ducking level {ducking_db}dB...")
            bg_clip = AudioFileClip(bg_music_path)
            
            # Loop bg music to span video duration
            bg_looped = audio_loop(bg_clip, duration=total_duration)
            
            # Convert ducking dB reduction to linear multiplier
            # e.g., -18dB -> 10^(-18/20) = 0.125
            ducking_mult = 10 ** (ducking_db / 20.0)
            bg_ducked = volumex(bg_looped, ducking_mult)
            
            # Overlay both audio sources (Voice track stays 100% volume, BG track ducked)
            from moviepy.audio.AudioClip import CompositeAudioClip
            mixed_audio = CompositeAudioClip([final_audio, bg_ducked])
            final_video = final_video.set_audio(mixed_audio)
            
        # Ensure output folder exists
        Path(output_filepath).parent.mkdir(parents=True, exist_ok=True)
        
        # Write final high-fidelity MP4 file using standard, Ryzen 3700x 16-thread safe encoding
        logging.info(f"Rendering high-fidelity MP4 to: {output_filepath}...")
        final_video.write_videofile(
            output_filepath,
            fps=config.DEFAULT_FPS,
            codec="libx264",
            audio_codec="aac",
            threads=16, # Maximizes Ryzen 5 3700x performance
            preset="ultrafast", # Renders short vertical content in seconds
            logger='bar' # Show standard progress bar in console so they know it isn't stuck
        )
        
        # Explicitly close all audio and video file handles to free system memory
        final_video.close()
        for c in scene_clips:
            c.close()
        logging.info("Video Compilation completed successfully!")
        return True
        
    except Exception as e:
        logging.error(f"Failed to compile final short video: {e}")
        return False
