import gc
import sys
import torch
import logging
from pathlib import Path
from diffusers import StableDiffusionPipeline, DPMSolverMultistepScheduler

# Add project root to sys.path to allow importing config when run directly
sys.path.append(str(Path(__file__).resolve().parent.parent))

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

_SD_PIPELINE = None

def init_pipeline():
    """
    Loads Stable Diffusion 1.5.
    Dynamically auto-detects CUDA GPU availability:
    - If CUDA is available: loads in FP16 (faster, lower VRAM) on GPU.
    - If CUDA is not available: falls back to CPU in FP32 (to ensure operator compatibility).
    """
    global _SD_PIPELINE
    if _SD_PIPELINE is not None:
        return _SD_PIPELINE
        
    import config
    
    # Dynamic device & precision selection to support AMD Radeon / Non-NVIDIA setups gracefully
    if torch.cuda.is_available():
        device = "cuda"
        dtype = torch.float16
        variant = "fp16"
        logging.info("Initializing Stable Diffusion Pipeline on CUDA GPU (FP16)...")
    else:
        device = "cpu"
        dtype = torch.float32
        variant = None
        logging.info("CUDA not found. Initializing Stable Diffusion Pipeline on CPU (FP32)...")
        
    try:
        pipe = StableDiffusionPipeline.from_pretrained(
            config.SD_MODEL_ID,
            torch_dtype=dtype,
            variant=variant,
            safety_checker=None if not config.SD_SAFETY_CHECKER else True,
            requires_safety_checker=config.SD_SAFETY_CHECKER
        )
        
        pipe = pipe.to(device)
        
        # Fast state-of-the-art DPM scheduler
        pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config)
        
        # Memory Optimizations
        logging.info("Applying memory saving optimizations to SD pipeline...")
        pipe.enable_attention_slicing() # Cuts memory spikes by dividing attention computation
        
        # Optional: enable xformers if on GPU
        if device == "cuda":
            try:
                pipe.enable_xformers_memory_efficient_attention()
                logging.info("Enabled xFormers memory-efficient attention.")
            except Exception:
                logging.info("xFormers not installed or not supported. Proceeding with standard attention slicing.")
            
        _SD_PIPELINE = pipe
        logging.info(f"Stable Diffusion Pipeline fully loaded on {device.upper()}.")
        return _SD_PIPELINE
    except Exception as e:
        logging.critical(f"Failed to load Stable Diffusion pipeline: {e}")
        return None

def beautify_prompt(prompt: str) -> str:
    """
    Appends premium cinematic or studio presentation modifiers to the raw prompt 
    to maximize the photorealistic output of Stable Diffusion 1.5.
    """
    prompt_lower = prompt.lower()
    
    # Check if this is a product promo backdrop or standard image
    is_product = any(k in prompt_lower for k in ["product", "backdrop", "marble", "studio", "surface", "table", "display", "presentation"])
    
    if is_product:
        extra = "luxury product presentation backdrop, clean soft studio lighting, soft shadows, highly detailed, elegant composition, photorealistic, 8k"
    else:
        extra = "highly detailed, cinematic lighting, photorealistic, 8k, sharp focus, rich colors, professional photography, masterpiece"
        
    # Check for existing words to avoid duplication
    additions = []
    for token in extra.split(", "):
        if token.strip().lower() not in prompt_lower:
            additions.append(token.strip())
            
    if additions:
        return f"{prompt.rstrip('., ')}, {', '.join(additions)}"
    return prompt

def generate_image(prompt: str, output_path: str, negative_prompt: str = None, progress_callback=None, aspect_ratio: str = "9:16") -> bool:
    """
    Generates a single high-quality image of the specified aspect ratio for video frames.
    Natively maps sizes to avoid repetitive structures or bad proportions.
    """
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    
    pipe = init_pipeline()
    if pipe is None:
        logging.error("Image generation skipped: SD pipeline failed to initialize.")
        return False
        
    # Apply dynamic prompt beautifier
    prompt = beautify_prompt(prompt)
        
    neg = negative_prompt or (
        "ugly, deformed, noisy, blurry, low contrast, low resolution, bad anatomy, "
        "duplicate, worst quality, out of frame, signature, watermark, logo, text, "
        "drawing, cartoon, anime, illustration, sketch, painting, 3d render (cartoon)"
    )
    
    # Configure width and height based on aspect ratio mapping table
    if aspect_ratio == "16:9":
        width, height = 1024, 576
    elif aspect_ratio == "1:1":
        width, height = 768, 768
    else:  # "9:16"
        width, height = 576, 1024
        
    steps = 25 # DPM scheduler yields studio quality in 20-25 steps
    
    # Define local callback wrapper for progress updates
    def sd_callback(step: int, timestep: int, latents):
        if progress_callback:
            try:
                progress_callback(step, steps)
            except Exception:
                pass
    
    logging.info(f"Generating image ({width}x{height}) for prompt: '{prompt[:60]}...'")
    try:
        with torch.inference_mode():
            image = pipe(
                prompt=prompt,
                negative_prompt=neg,
                num_inference_steps=steps,
                guidance_scale=7.5,
                width=width,
                height=height,
                callback=sd_callback,
                callback_steps=1
            ).images[0]
            
        image.save(output_path)
        logging.info(f"Successfully saved generated image to: {output_path}")
        return True
    except Exception as e:
        logging.error(f"Failed to generate image: {e}")
        return False

def clear_gpu_memory():
    """
    Purges SD pipeline from GPU memory and empties CUDA cache.
    Ensures 0% active GPU VRAM consumption after image assets are created.
    """
    global _SD_PIPELINE
    if _SD_PIPELINE is not None:
        logging.info("Purging Stable Diffusion from GPU VRAM...")
        del _SD_PIPELINE
        _SD_PIPELINE = None
        
    # Standard PyTorch memory purge
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
        torch.cuda.ipc_collect()
    logging.info("GPU VRAM cleared.")

if __name__ == "__main__":
    # Quick standalone test
    import config
    test_out = str(config.OUTPUTS_DIR / "test_sd.png")
    prompt = "A majestic fantasy castle perched on a vertical cliff edge, epic scale, cinematic lighting, photorealistic, 8k"
    if generate_image(prompt, test_out):
        clear_gpu_memory()
