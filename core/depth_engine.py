import sys
import torch
import logging
from pathlib import Path
from PIL import Image
import numpy as np

# Add project root to sys.path
sys.path.append(str(Path(__file__).resolve().parent.parent))

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

_DEPTH_PIPELINE = None

def init_depth_pipeline():
    """
    Loads the Hugging Face Depth Anything Small model.
    Auto-detects CUDA GPU availability to run fast.
    """
    global _DEPTH_PIPELINE
    if _DEPTH_PIPELINE is not None:
        return _DEPTH_PIPELINE
        
    try:
        from transformers import pipeline
        
        # Select device
        device = 0 if torch.cuda.is_available() else -1
        device_name = "CUDA GPU" if device == 0 else "CPU"
        logging.info(f"Initializing Depth Estimation pipeline on {device_name}...")
        
        # Load the state-of-the-art Depth Anything Small model (only ~100MB)
        _DEPTH_PIPELINE = pipeline(
            "depth-estimation", 
            model="LiheYoung/depth-anything-small-hf", 
            device=device
        )
        logging.info("Depth Estimation pipeline fully loaded.")
        return _DEPTH_PIPELINE
    except Exception as e:
        logging.error(f"Failed to load Depth Estimation pipeline: {e}")
        return None

def get_depth_map(image_path: str, output_path: str = None) -> np.ndarray:
    """
    Generates a grayscale depth map from a standard image file.
    Optionally saves it to a file.
    """
    pipe = init_depth_pipeline()
    if pipe is None:
        logging.error("Depth estimation skipped: Pipeline failed to initialize.")
        return None
        
    try:
        logging.info(f"Estimating depth map for: {image_path}...")
        img = Image.open(image_path)
        
        # Run prediction
        result = pipe(img)
        depth_pil = result["depth"] # This is a PIL Image (L mode grayscale)
        
        if output_path:
            depth_pil.save(output_path)
            logging.info(f"Saved depth map to: {output_path}")
            
        return np.array(depth_pil)
    except Exception as e:
        logging.error(f"Failed to estimate depth map: {e}")
        return None

if __name__ == "__main__":
    # Standalone test
    import config
    test_img = str(config.OUTPUTS_DIR / "test_sd.png")
    test_out = str(config.OUTPUTS_DIR / "test_depth.png")
    if Path(test_img).exists():
        get_depth_map(test_img, test_out)
    else:
        print("Run core/image_gen.py first to create a test image!")
