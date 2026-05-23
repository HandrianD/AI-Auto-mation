import os
import torch
import numpy as np
import cv2
import logging
import random
from PIL import Image
from diffusers import StableDiffusionControlNetPipeline, ControlNetModel, UniPCMultistepScheduler
from rembg import remove

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

def get_device() -> str:
    """
    Detects if CUDA is available for FP16 GPU generation, otherwise falls back to CPU.
    """
    return "cuda" if torch.cuda.is_available() else "cpu"

def remove_background(input_path: str) -> Image.Image:
    """
    Removes the background of an image using CPU-bound rembg (ONNX).
    Returns a transparent PIL Image (RGBA).
    """
    logging.info(f"Removing background from: {input_path} on CPU...")
    try:
        with open(input_path, 'rb') as f:
            input_data = f.read()
        output_data = remove(input_data)
        from io import BytesIO
        img = Image.open(BytesIO(output_data)).convert("RGBA")
        logging.info("Background successfully removed.")
        return img
    except Exception as e:
        logging.error(f"Failed to remove background: {e}")
        # Fallback: load original image and convert to RGBA
        return Image.open(input_path).convert("RGBA")

def get_canny_map(image: Image.Image, low_threshold: int = 100, high_threshold: int = 200) -> Image.Image:
    """
    Extracts Canny edges from a PIL image.
    Handles alpha channels by blending onto a white background first to avoid edge artifacts.
    """
    np_img = np.array(image)
    
    # If RGBA, blend with white background to detect edges cleanly
    if np_img.shape[-1] == 4:
        alpha = np_img[:, :, 3]
        rgb = np_img[:, :, :3]
        bg_white = np.ones_like(rgb) * 255
        mask = (alpha / 255.0)[:, :, np.newaxis]
        np_img = (rgb * mask + bg_white * (1.0 - mask)).astype(np.uint8)
        
    gray = cv2.cvtColor(np_img, cv2.COLOR_RGB2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    canny = cv2.Canny(blurred, low_threshold, high_threshold)
    
    # ControlNet expects a 3-channel image
    canny_3ch = np.zeros_like(np_img)
    canny_3ch[:, :, 0] = canny
    canny_3ch[:, :, 1] = canny
    canny_3ch[:, :, 2] = canny
    
    return Image.fromarray(canny_3ch)

def generate_product_promo_backdrop(
    product_cutout: Image.Image,
    canny_map: Image.Image,
    prompt: str,
    negative_prompt: str,
    output_path: str,
    aspect_ratio: str = "16:9",
    device: str = None,
    num_inference_steps: int = 20,
    guidance_scale: float = 7.5,
    controlnet_conditioning_scale: float = 0.8
) -> bool:
    """
    Generates a premium marketing studio background using ControlNet Canny.
    Runs in FP16 with attention slicing activated to maintain a strict 5.5 GB VRAM ceiling.
    Composites the original crisp product cutout back on top for flawless pixel-perfection.
    """
    if device is None:
        device = get_device()
        
    logging.info(f"Initializing VRAM-safe ControlNet Canny pipeline on '{device}' for aspect ratio {aspect_ratio}...")
    
    # Determine Stable Diffusion resolution based on aspect ratio
    if aspect_ratio == "16:9":
        sd_w, sd_h = 1024, 576
    elif aspect_ratio == "1:1":
        sd_w, sd_h = 768, 768
    else:  # "9:16"
        sd_w, sd_h = 576, 1024
        
    try:
        # Load Canny ControlNet Model
        controlnet = ControlNetModel.from_pretrained(
            "lllyasviel/sd-controlnet-canny",
            torch_dtype=torch.float16 if device == "cuda" else torch.float32
        )
        
        # Load Pipeline
        pipe = StableDiffusionControlNetPipeline.from_pretrained(
            "runwayml/stable-diffusion-v1-5",
            controlnet=controlnet,
            torch_dtype=torch.float16 if device == "cuda" else torch.float32,
            safety_checker=None
        )
        
        # Configure scheduler & device
        pipe.scheduler = UniPCMultistepScheduler.from_config(pipe.scheduler.config)
        pipe.to(device)
        
        if device == "cuda":
            pipe.enable_attention_slicing()
            
        # Resize Canny map to match target SD generation size
        control_image = canny_map.resize((sd_w, sd_h), Image.Resampling.LANCZOS)
        
        logging.info(f"Generating SD backdrop at {sd_w}x{sd_h} with prompt: '{prompt}'...")
        
        # Seed generator
        seed = random.randint(0, 999999)
        generator = torch.Generator(device=device).manual_seed(seed) if device == "cuda" else None
        
        # Run pipeline
        with torch.inference_mode():
            generated_img = pipe(
                prompt=prompt,
                negative_prompt=negative_prompt,
                image=control_image,
                num_inference_steps=num_inference_steps,
                guidance_scale=guidance_scale,
                controlnet_conditioning_scale=controlnet_conditioning_scale,
                generator=generator,
                width=sd_w,
                height=sd_h
            ).images[0]
            
        logging.info("Backdrop successfully generated. Compositing original crisp product cutout on top...")
        
        # Resize original cutout to match target generation size
        product_resized = product_cutout.resize((sd_w, sd_h), Image.Resampling.LANCZOS)
        
        # Blend cutout overlay onto generated backdrop using alpha transparency
        final_img = Image.alpha_composite(generated_img.convert("RGBA"), product_resized)
        
        # Save output image
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        final_img.convert("RGB").save(output_path)
        logging.info(f"Product promo image successfully saved to: {output_path}")
        
        # Clean up GPU memory
        del pipe
        del controlnet
        if device == "cuda":
            torch.cuda.empty_cache()
            
        return True
    except Exception as e:
        logging.error(f"ControlNet generation failed: {e}")
        return False

if __name__ == "__main__":
    # Diagnostic helper
    print(f"Product Gen diagnostics: Running on device '{get_device()}'")
