import os
import json
import asyncio
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List
from fastapi import FastAPI, BackgroundTasks, HTTPException, UploadFile, File
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import config
from core.script_gen import generate_script
from core.tts_gen import generate_speech
from core.image_gen import generate_image, clear_gpu_memory
from core.video_engine import compile_video
from core.product_gen import remove_background as remove_bg, get_canny_map, generate_product_promo_backdrop
from core.clipper import fetch_video_metadata, analyze_viral_moments_with_llm, smart_crop_video
from core.uploader import open_browser_for_login, upload_short_to_youtube

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

app = FastAPI(title="Local AI Short Video Automation Suite")

# Ensure sub-directories are mapped and exist
config.MUSIC_DIR.mkdir(parents=True, exist_ok=True)
config.OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

# Global logging queue for SSE stream
log_queue = asyncio.Queue()

async def emit_log(message: str):
    """Pushes a step progress message to the SSE web queue."""
    logging.info(f"[PIPELINE LOG] {message}")
    await log_queue.put(message)

class VideoRequest(BaseModel):
    prompt: str
    niche: str = "Fun Facts"
    voice: str = "af_bella"
    speed: float = 1.0
    motion_style: str = "Zoom In"
    music_file: Optional[str] = None
    ducking_db: float = -18.0
    highlight_color: str = "#FFE600"
    font_size: int = 50
    # L.A.V.A. Pro Customizations
    mode: str = "story"  # "story" or "promo"
    aspect_ratio: str = "9:16"  # "9:16", "16:9", "1:1"
    product_image: Optional[str] = None
    product_name: Optional[str] = None
    # 3D Parallax & Subject Animation Suite
    subject_animation: str = "None"
    enable_3d_parallax: bool = False
    animation_speed: float = 1.0
    parallax_intensity: float = 0.8
    auto_upload: bool = False
    caption_preset: str = "classic"
    document_path: Optional[str] = None

class ClipAnalyzeRequest(BaseModel):
    url: str

class ClipItem(BaseModel):
    start_time: str
    end_time: str
    title: str
    summary: str

class ClipGenerateRequest(BaseModel):
    url: str
    clips: List[ClipItem]
    aspect_ratio: str = "9:16"
    auto_upload: bool = False

class UploadRequest(BaseModel):
    filename: str
    title: str
    description: str

# Auto Uploader Endpoints
@app.get("/api/uploader/login/{platform}")
async def uploader_login(platform: str):
    """Triggers the Chromium window for manual login."""
    loop = asyncio.get_running_loop()
    # Run in executor so it doesn't block FastAPI while waiting for user to close browser
    loop.run_in_executor(None, open_browser_for_login, platform)
    return {"status": "success", "message": f"Browser launched for {platform}. Please log in and close the window."}

@app.post("/api/uploader/upload")
async def uploader_upload(req: UploadRequest):
    """Triggers the automated Playwright uploader for an existing generated short video."""
    video_path = config.OUTPUTS_DIR / req.filename
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Video file not found on disk.")
        
    loop = asyncio.get_running_loop()
    await emit_log(f"🚀 Manual One-Click Auto-Upload initiated for {req.filename}...")
    success = await loop.run_in_executor(
        None, upload_short_to_youtube, str(video_path), req.title, req.description
    )
    if success:
        await emit_log("✅ Manual upload completed successfully!")
        return {"status": "success", "message": "Video successfully published to YouTube!"}
    else:
        await emit_log("❌ Manual upload failed. Check uploader logs.")
        raise HTTPException(status_code=500, detail="Automated upload failed. Check local console logs.")

# SSE Streaming Endpoint
@app.get("/api/logs")
async def stream_logs():
    """Streams real-time generation progress logs to the frontend via EventSource."""
    async def log_generator():
        await emit_log("Control Dashboard connected to local engine.")
        while True:
            log_msg = await log_queue.get()
            yield f"data: {log_msg}\n\n"
            # Prevent infinite queue build-up by letting event loop breathe
            await asyncio.sleep(0.01)
            
    return StreamingResponse(log_generator(), media_type="text/event-stream")

# Fetch all local background tracks
@app.get("/api/music")
async def list_music():
    """Lists all available .mp3 background tracks in the music/ folder."""
    music_path = config.MUSIC_DIR
    files = [f.name for f in music_path.glob("*.mp3")]
    return {"music_tracks": files}

# Fetch all compiled outputs
@app.get("/api/videos")
async def list_videos():
    """Lists all successfully rendered vertical short videos in outputs/."""
    outputs_path = config.OUTPUTS_DIR
    files = [f.name for f in outputs_path.glob("*.mp4")]
    return {"videos": sorted(files, reverse=True)}

# Fetch video files directly for GUI playback
@app.get("/video/{filename}")
async def get_video_file(filename: str):
    """Exposes static mp4 files to the html video component securely."""
    file_path = config.OUTPUTS_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Short video not found on disk.")
    return FileResponse(str(file_path))

# Product Image Upload Endpoint
@app.post("/api/upload-product")
async def upload_product(file: UploadFile = File(...)):
    """
    Saves the uploaded product image to the outputs/uploads folder and returns its filepath.
    """
    upload_dir = config.OUTPUTS_DIR / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    import time
    safe_filename = f"prod_{int(time.time())}_{file.filename.replace(' ', '_')}"
    file_path = upload_dir / safe_filename
    
    try:
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)
        logging.info(f"Uploaded product file saved to: {file_path}")
        return {"filepath": str(file_path), "filename": safe_filename}
    except Exception as e:
        logging.error(f"Failed to save uploaded product image: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to upload product image: {str(e)}")

# Document Upload Endpoint
@app.post("/api/upload-doc")
async def upload_document(file: UploadFile = File(...)):
    """
    Saves the uploaded PDF or TXT document to the config.DOCS_DIR folder and returns its path.
    """
    upload_dir = config.DOCS_DIR
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    import time
    safe_filename = f"doc_{int(time.time())}_{file.filename.replace(' ', '_')}"
    file_path = upload_dir / safe_filename
    
    try:
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)
        logging.info(f"Uploaded document saved to: {file_path}")
        return {"filepath": str(file_path), "filename": safe_filename}
    except Exception as e:
        logging.error(f"Failed to save uploaded document: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to upload document: {str(e)}")

# Core Trigger Endpoint
@app.post("/api/generate")
async def trigger_generation(req: VideoRequest, background_tasks: BackgroundTasks):
    """
    Triggers the sequential generation process in an async background task.
    Allows immediate REST response while GPU/CPU pipeline compiles.
    """
    background_tasks.add_task(run_pipeline, req)
    return {"status": "queued", "message": "Video compilation successfully queued in background."}

async def run_pipeline(req: VideoRequest):
    """
    Core L.A.V.A. Pro automated orchestrator. Manages model load sequencing, 
    CPU background removal, low-VRAM ControlNet, and aspect-ratio compilation.
    """
    # Create unique output directory for intermediate assets
    import time
    run_id = f"short_{int(time.time())}"
    run_dir = config.OUTPUTS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    
    img_dir = run_dir / "images"
    audio_dir = run_dir / "audio"
    img_dir.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        # Step 1: LLM Scripting
        loop = asyncio.get_running_loop()
        
        script = None
        if req.mode == "doc" and req.document_path:
            await emit_log(f"Phase 1: Digesting uploaded document from path: {req.document_path}...")
            doc_path = Path(req.document_path)
            doc_text = ""
            try:
                if doc_path.suffix.lower() == ".txt":
                    with open(doc_path, "r", encoding="utf-8", errors="ignore") as f:
                        doc_text = f.read()
                elif doc_path.suffix.lower() == ".pdf":
                    import pypdf
                    reader = pypdf.PdfReader(str(doc_path))
                    text_parts = []
                    for page in reader.pages:
                        t = page.extract_text()
                        if t:
                            text_parts.append(t)
                    doc_text = "\n".join(text_parts)
                else:
                    raise ValueError(f"Unsupported document format: {doc_path.suffix}")
                    
                if not doc_text.strip():
                    raise ValueError("Document appears to be empty or unreadable.")
            except Exception as e:
                await emit_log(f"Error reading document: {e}. Falling back to standard prompt script.")
                doc_text = ""
                
            if doc_text:
                await emit_log("Document parsed successfully! Summarizing and compiling script with Ollama...")
                from core.script_gen import generate_script_from_doc
                script = await loop.run_in_executor(
                    None,
                    lambda: generate_script_from_doc(doc_text, req.niche, subject_animation=req.subject_animation)
                )
                
        if script is None:
            await emit_log("Phase 1: Querying local LLM (Ollama) for structured short script...")
            # Structure the script prompt dynamically based on mode
            idea_prompt = req.prompt
            selected_niche = req.niche
            if req.mode == "promo":
                selected_niche = "Product Promo"
                if req.product_name:
                    idea_prompt = f"Product: {req.product_name}. Instruction/Niche Details: {req.prompt}"
                    
            script = await loop.run_in_executor(
                None, 
                lambda: generate_script(idea_prompt, selected_niche, subject_animation=req.subject_animation)
            )
        
        await emit_log(f"Script compiled! Scenes generated: {len(script.get('scenes', []))}")
        await emit_log(json.dumps(script, indent=2))
        
        # Step 2: Voice Over Generation
        await emit_log(f"Phase 2: Initializing voiceover pipeline. Voice selected: {req.voice}...")
        scenes = script.get("scenes", [])
        for idx, scene in enumerate(scenes):
            scene_idx = idx + 1
            narr_text = scene.get("narration", "")
            audio_out = str(audio_dir / f"scene_{scene_idx}.wav")
            
            await emit_log(f"Voice Synth [Scene {scene_idx}/{len(scenes)}]: '{narr_text[:40]}...'")
            success = await loop.run_in_executor(
                None, generate_speech, narr_text, audio_out, req.voice, req.speed
            )
            if not success:
                await emit_log(f"Warning: Scene {scene_idx} TTS generation failed. Utilizing fallback.")
                
        await emit_log("TTS compilation completed.")
        
        # Step 3: Image Generation (Story vs Promo Mode)
        if req.mode == "promo" and req.product_image:
            await emit_log("Phase 3: Launching Product Promotion Studio. Initializing CPU background removal...")
            
            # 1. Background removal (CPU)
            product_cutout = await loop.run_in_executor(None, remove_bg, req.product_image)
            
            # 2. Canny edge mapping (CPU)
            await emit_log("Extracting Canny edge maps from product photo...")
            canny_map = await loop.run_in_executor(None, get_canny_map, product_cutout)
            
            # Save visual reference of cutout & canny edge maps
            cutout_path = run_dir / "product_cutout.png"
            canny_path = run_dir / "product_canny.png"
            product_cutout.save(cutout_path)
            canny_map.save(canny_path)
            
            await emit_log("Initializing Stable Diffusion + ControlNet Canny GPU Pipeline...")
            for idx, scene in enumerate(scenes):
                scene_idx = idx + 1
                visual_prompt = scene.get("visual_prompt", "")
                if isinstance(visual_prompt, dict):
                    visual_prompt = ", ".join(str(v) for v in visual_prompt.values())
                elif not isinstance(visual_prompt, str):
                    visual_prompt = str(visual_prompt)
                img_out = str(img_dir / f"scene_{scene_idx}.png")
                
                await emit_log(f"ControlNet Gen [Scene {scene_idx}/{len(scenes)}]: '{visual_prompt[:45]}...'")
                
                # Offload ControlNet backdrop generation
                success = await loop.run_in_executor(
                    None,
                    lambda p=visual_prompt, o=img_out:
                        generate_product_promo_backdrop(
                            product_cutout=product_cutout,
                            canny_map=canny_map,
                            prompt=p,
                            negative_prompt="deformed, bad anatomy, text, watermarks, blurry, low resolution, ugly, noisy",
                            output_path=o,
                            aspect_ratio=req.aspect_ratio
                        )
                )
                if not success:
                    await emit_log(f"Warning: Scene {scene_idx} ControlNet failed. Creating fallback dark solid canvas.")
                    from PIL import Image
                    fallback_img = Image.new("RGB", (768, 768), color=(30, 30, 30))
                    fallback_img.save(img_out)
        else:
            # Regular Story Video Mode
            await emit_log("Phase 3: Initializing Stable Diffusion 1.5 pipeline. Allocating resources...")
            for idx, scene in enumerate(scenes):
                scene_idx = idx + 1
                visual_prompt = scene.get("visual_prompt", "")
                if isinstance(visual_prompt, dict):
                    visual_prompt = ", ".join(str(v) for v in visual_prompt.values())
                elif not isinstance(visual_prompt, str):
                    visual_prompt = str(visual_prompt)
                img_out = str(img_dir / f"scene_{scene_idx}.png")
                
                await emit_log(f"Visual Gen [Scene {scene_idx}/{len(scenes)}]: '{visual_prompt[:45]}...'")
                
                # Setup thread-safe progress reporter callback
                def make_progress_callback(s_idx):
                    def progress_callback(step: int, total_steps: int):
                        percent = int((step / total_steps) * 100)
                        asyncio.run_coroutine_threadsafe(
                            emit_log(f"Rendering [Scene {s_idx}/{len(scenes)}]: Step {step}/{total_steps} ({percent}%)"),
                            loop
                        )
                    return progress_callback
                
                # Offload synchronous SD run with progress updates
                success = await loop.run_in_executor(
                    None, 
                    lambda p=visual_prompt, o=img_out, cb=make_progress_callback(scene_idx): 
                        generate_image(p, o, progress_callback=cb, aspect_ratio=req.aspect_ratio)
                )
                if not success:
                    await emit_log(f"Warning: Scene {scene_idx} image failed. Creating fallback dark solid canvas.")
                    from PIL import Image
                    fallback_img = Image.new("RGB", (576, 1024), color=(30, 30, 30))
                    fallback_img.save(img_out)
                    
        # Step 4: Strict VRAM Clearance
        await emit_log("Image generation completed. Purging pipelines and clearing PyTorch GPU VRAM cache...")
        await loop.run_in_executor(None, clear_gpu_memory)
        
        # Step 5: MoviePy / FFmpeg Compile
        await emit_log("Phase 4: Initiating multi-track video composer with custom aspect ratio scaling...")
        
        final_video_name = f"{run_id}_final.mp4"
        final_video_path = str(config.OUTPUTS_DIR / final_video_name)
        
        bg_music_full_path = None
        if req.music_file:
            bg_music_full_path = str(config.MUSIC_DIR / req.music_file)
            
        success = await loop.run_in_executor(
            None, compile_video, script, img_dir, audio_dir, final_video_path, 
            bg_music_full_path, req.ducking_db, req.motion_style, 
            req.highlight_color, req.font_size, req.aspect_ratio,
            req.subject_animation, req.enable_3d_parallax, req.animation_speed,
            req.parallax_intensity, req.caption_preset
        )
        
        if success:
            await emit_log(f"🎉 RENDER SUCCESSFUL! Saved as: {final_video_name}")
            
            if req.auto_upload:
                await emit_log("🚀 Initiating YouTube Auto-Upload...")
                upload_title = f"{req.prompt[:50]} #shorts"
                upload_desc = f"Generated by AI Automator. {req.prompt}\n#shorts #ai #automation"
                up_success = await loop.run_in_executor(
                    None, upload_short_to_youtube, final_video_path, upload_title, upload_desc
                )
                if up_success:
                    await emit_log("✅ Video automatically published to YouTube!")
                else:
                    await emit_log("❌ Automated upload failed. Check the logs.")
                    
            await emit_log(f"FINISHED_SUCCESS:{final_video_name}")
        else:
            await emit_log("❌ Error during compilation stitching. Compilation pipeline aborted.")
            
    except Exception as e:
        await emit_log(f"❌ Pipeline failed with severe exception: {str(e)}")
        # Safeguard memory cleanup
        await loop.run_in_executor(None, clear_gpu_memory)

# Clipper Endpoints
@app.post("/api/clipper/analyze")
async def clipper_analyze(req: ClipAnalyzeRequest):
    """Downloads YouTube subs and passes to Ollama to find viral clips."""
    await emit_log("Clipper: Fetching video metadata and auto-subtitles...")
    loop = asyncio.get_running_loop()
    
    metadata = await loop.run_in_executor(None, fetch_video_metadata, req.url)
    if "error" in metadata:
        raise HTTPException(status_code=400, detail=metadata["error"])
        
    await emit_log(f"Clipper: Analyzing transcript for '{metadata['title']}' with Ollama...")
    
    clips = await analyze_viral_moments_with_llm(metadata["transcript"])
    if not isinstance(clips, list) or not clips:
        raise HTTPException(status_code=500, detail="Ollama returned an empty or invalid clip analysis.")
    if isinstance(clips[0], dict) and "error" in clips[0]:
        raise HTTPException(status_code=500, detail=clips[0]["error"])
        
    await emit_log(f"Clipper: Discovered {len(clips)} viral moments!")
    return {"metadata": metadata, "clips": clips}

@app.post("/api/clipper/generate")
async def clipper_generate(req: ClipGenerateRequest, background_tasks: BackgroundTasks):
    """Queues the selected clips for batch processing."""
    background_tasks.add_task(run_clipper_batch, req)
    return {"status": "queued", "message": f"Queued {len(req.clips)} clips for batch generation."}

async def run_clipper_batch(req: ClipGenerateRequest):
    loop = asyncio.get_running_loop()
    try:
        await emit_log(f"Clipper Batch: Starting download and smart cropping for {len(req.clips)} clips...")
        for i, clip in enumerate(req.clips):
            clip_name = f"clip_{i+1}_{clip.title.replace(' ', '_')}.mp4"
            await emit_log(f"Clipper Batch [{i+1}/{len(req.clips)}]: Processing '{clip.title}'...")
            
            def sync_emit(msg):
                asyncio.run_coroutine_threadsafe(emit_log(msg), loop)
                
            # Run crop job
            output_path = await loop.run_in_executor(
                None, smart_crop_video, req.url, clip.start_time, clip.end_time, clip_name, req.aspect_ratio, sync_emit
            )
            await emit_log(f"🎉 CLIP RENDER SUCCESSFUL! Saved as: {clip_name}")
            
            if req.auto_upload:
                await emit_log(f"🚀 Auto-uploading {clip_name} to YouTube...")
                upload_title = f"{clip.title[:50]} #shorts"
                upload_desc = f"{clip.summary}\n#shorts #viral #clip"
                output_full_path = str(config.OUTPUT_DIR / clip_name)
                up_success = await loop.run_in_executor(
                    None, upload_short_to_youtube, output_full_path, upload_title, upload_desc
                )
                if up_success:
                    await emit_log(f"✅ {clip_name} published to YouTube!")
                else:
                    await emit_log(f"❌ Upload failed for {clip_name}.")
            
        await emit_log("FINISHED_SUCCESS:Batch Output Complete")
    except Exception as e:
        await emit_log(f"❌ Clipper Batch failed with exception: {str(e)}")

# Serve GUI static panel - Always map / static paths last
app.mount("/", StaticFiles(directory="public", html=True), name="public")

if __name__ == "__main__":
    import uvicorn
    import threading
    import webbrowser
    
    def open_browser():
        webbrowser.open("http://127.0.0.1:8000")
        
    # Wait 1.5 seconds to give uvicorn time to bind to the port
    threading.Timer(1.5, open_browser).start()
    
    uvicorn.run(app, host="127.0.0.1", port=8000)
