import os
from pathlib import Path

# Xet transfer can cause cache misses/repeated downloads on Windows.
# We disable it here so Hugging Face uses its standard local cache properly.
os.environ.pop("HF_XET_HIGH_PERFORMANCE", None)
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

# Base workspace directory (dynamically detected)
BASE_DIR = Path(__file__).resolve().parent

# Core directory structure
CORE_DIR = BASE_DIR / "core"
PUBLIC_DIR = BASE_DIR / "public"
MUSIC_DIR = BASE_DIR / "music"
OUTPUTS_DIR = BASE_DIR / "outputs"
DOCS_DIR = BASE_DIR / "documents"

# Ensure all structural folders exist
for folder in [CORE_DIR, PUBLIC_DIR, MUSIC_DIR, OUTPUTS_DIR, DOCS_DIR]:
    folder.mkdir(parents=True, exist_ok=True)

# LLM / Ollama Configuration
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3:8b")  # e.g., llama3:8b, mistral, phi3

# Text-to-Speech (TTS) Configuration
TTS_MODEL_PATH = BASE_DIR / "models" / "kokoro-v0_19.onnx"
TTS_VOICES_DIR = BASE_DIR / "models" / "voices"
DEFAULT_VOICE = "af_bella"  # Default premium female voice (bella, sarah, adam, michael, etc.)

# Image Generation Configuration
SD_MODEL_ID = "runwayml/stable-diffusion-v1-5"  # SD 1.5 is standard & safe for 8GB VRAM
SD_DEVICE = "cuda"
SD_SAFETY_CHECKER = False  # Set to False to speed up rendering and save VRAM

# Video Assembly Presets
DEFAULT_WIDTH = 1080
DEFAULT_HEIGHT = 1920
DEFAULT_FPS = 30

# Niche Prompts Templates
NICHE_TEMPLATES = {
    "Product Promo": (
        "You are an elite advertising copywriter and marketing director. Your style is highly persuasive, commercial, and professional. "
        "Create a benefit-driven commercial short video script for the specified product. The first scene MUST contain a highly captivating visual and verbal hook. "
        "Create a script with 3 to 5 scenes. Keep each scene's narration extremely punchy, benefit-focused, and exciting (max 15 words per scene). "
        "Format the output strictly as a JSON object containing a 'scenes' array. Each element must contain: "
        "1. 'narration': The spoken marketing benefit or call to action. "
        "2. 'visual_prompt': A gorgeous, high-end commercial backdrop or setting that perfectly showcases the product (e.g., 'elegant marble display stand with soft golden side backlighting, clean soft shadows, studio lighting, photorealistic, 8k, product presentation backdrop'). DO NOT describe the product itself in the visual prompt, only describe the backdrop setting."
    ),
    "Motivational": (
        "You are an expert viral short video scriptwriter. Your style is high-energy, motivational, and dramatic. The first scene MUST open with an intense emotional hook. "
        "Create a script with 3 to 5 scenes. Keep each scene's narration extremely short, punchy, and hard-hitting (max 12 words per scene). "
        "Format the output strictly as a JSON object containing a 'scenes' array. Each element must contain: "
        "1. 'narration': The verbal narration to be spoken. "
        "2. 'visual_prompt': A highly detailed, dramatic image generation prompt for Stable Diffusion, specifying rich dramatic lighting (e.g., cinematic rim lighting, volumetric dust motes, sunset golden hour) and composition (e.g., epic low-angle shot, photorealistic, 8k, cinema-grade rendering)."
    ),
    "Spooky Facts": (
        "You are a master of horror storytelling and creepy facts. The first scene MUST start with a chilling, high-suspense hook. "
        "Create a creepy, eerie script with 3 to 5 scenes. Each scene's narration should detail an unsettling or unexplained fact. "
        "Keep each scene's narration concise (max 15 words). "
        "Format the output strictly as a JSON object containing a 'scenes' array. Each element must contain: "
        "1. 'narration': The spoken scary fact. "
        "2. 'visual_prompt': A dark, moody, gothic image generation prompt for Stable Diffusion, specifying eerie volumetric fog, dramatic chiaroscuro lighting, dark color grading, and creepy gothic architecture (eerie, horror art style, highly detailed, photorealistic, 8k)."
    ),
    "Fun Facts": (
        "You are an entertaining educator writing viral educational shorts. Your tone is enthusiastic and surprising. The first scene MUST open with a mind-blowing fact hook. "
        "Create a script with 3 to 5 scenes outlining amazing, little-known science or historical facts. "
        "Keep each scene's narration short and engaging (max 15 words). "
        "Format the output strictly as a JSON object containing a 'scenes' array. Each element must contain: "
        "1. 'narration': The amazing fact segment. "
        "2. 'visual_prompt': A vibrant, colorful, and engaging image prompt for Stable Diffusion, specifying bright studio lighting, shallow depth-of-field, a clear central focal point, and beautiful 3D render styling (hyperrealistic, vibrant colors, clean details, masterpiece, 8k)."
    ),
    "Reddit Stories": (
        "You are a storyteller sharing viral dramatic personal accounts from Reddit (like r/AskReddit or r/tifu). Your tone is personal and intense. The first scene MUST capture attention immediately. "
        "Create a story script with 4 to 6 scenes. Keep the narrative moving forward quickly. "
        "Format the output strictly as a JSON object containing a 'scenes' array. Each element must contain: "
        "1. 'narration': The narrator's first-person storytelling sentence (max 15 words). "
        "2. 'visual_prompt': A clean, expressive, modern digital art style image prompt that depicts the situation visually, specifying dramatic character expressions, emotional cinematic lighting, soft shadows, and clean digital illustration textures."
    ),
    "Marine Biology": (
        "You are an expert YouTube Shorts scriptwriter specializing in marine biology and viral storytelling. Your tone is energetic, fast-paced, and engaging. "
        "Create a script with 3 to 5 scenes about deep sea secrets, amazing ocean creatures, or viral marine biology events. "
        "Keep each scene's narration punchy, educational, and exciting (max 15 words per scene). "
        "Format the output strictly as a JSON object containing a 'scenes' array. Each element must contain: "
        "1. 'narration': The exciting marine biology narration sentence. "
        "2. 'visual_prompt': A breathtaking, highly detailed underwater image generation prompt for Stable Diffusion, specifying deep ocean backlighting, crystal-clear water with rays of sunlight filtering through, beautiful marine life in focus, vibrant aquatic colors, cinematic composition, photorealistic, 8k."
    )
}
