# L.A.V.A. - Local AI Video Automation Suite

Welcome to **L.A.V.A.** (Local AI Video Automation)! This is an offline-friendly, premium AI video generation workspace designed for high-performance content creation, inspired by advanced platforms like Nullpk AI Content Studio. 

It leverages local large language models (LLMs) via **Ollama**, local speech synthesis (TTS), local computer vision depth mapping, and Stable Diffusion to compile fully customized, high-impact vertical shorts in seconds.

---

## 🤖 The AI Model Ecosystem: What Runs Where?

L.A.V.A. is built to be **100% cloud-independent** and **private**. Instead of relying on expensive cloud APIs, it runs highly specialized, offline AI models locally on your system, split strategically across your CPU and GPU for maximum performance:

### 1. 📄 Script & Text Processing (Powered by Ollama)
* **Model**: `llama3:8b` (Meta Llama 3, 8 Billion parameters)
* **Engine**: **Ollama** (Runs locally, utilizing CPU/GPU).
* **Role**: Summarizes PDF/TXT documents, writes highly engaging short-form narratives, and formats structured scene metadata.
* **Customizability**: Can be swapped easily inside `config.py` with `mistral`, `gemma:7b`, `phi3`, etc.

### 2. 🎨 Visual Generation (Powered by Stable Diffusion)
* **Model**: `runwayml/stable-diffusion-v1-5` + `lllyasviel/sd-controlnet-canny`
* **Engine**: **PyTorch / Diffusers** (Runs fully accelerated on your **GTX 1070 Ti 8GB** using standard offline HF cache).
* **Role**: Automatically generates high-quality backdrops and draws realistic foreground subjects.

### 3. 🎬 Depth & Background Removal (Powered by Computer Vision)
* **3D Parallax Depth**: `LiheYoung/depth-anything-small-hf` (Runs on GPU).
* **Background Isolator**: `u2net` via **ONNX Runtime** (Runs on GPU).
* **Role**: Creates dual-layer depth splits to animate characters separate from the backgrounds with zero parallax ghosting.

### 4. 🗣️ High-Fidelity Voice Synthesis (Powered by Kokoro ONNX)
* **Model**: `kokoro-v0_19.onnx` + custom offline voices (Runs on CPU/GPU via ONNX).
* **Role**: Synthesizes human-like voiceovers with professional expressions offline in seconds.

### 5. 🎞️ Video Compilation (Powered by MoviePy)
* **Engine**: **MoviePy** (Runs multi-threaded on your **Ryzen 3700X** utilizing all 16 threads).
* **Role**: Handles overlaying, transitions, subtitle presets rendering, background music ducking, and rendering the final `.mp4` file.

---


## ⚠️ Critical Prerequisites

To achieve blistering render speeds on a **GTX 1070 Ti (8GB)** and Ryzen 3700X, you must install the correct environments:

### 1. Python 3.11 (Required)
You **must** use Python 3.10 or 3.11. Newer versions (Python 3.12, 3.13, 3.14) are **not** compatible because the PyTorch team does not compile prepackaged GPU/CUDA wheels for them yet, which would force the installation into CPU-only mode.
- **Recommended Release**: [Python 3.11.9 (64-bit)](https://www.python.org/downloads/release/python-3119/)
- **CRITICAL**: During the Python installation wizard, you **MUST** check the box that says **"Add python.exe to PATH"** at the bottom of the first setup window.

### 2. Ollama Local LLM Runner
- **Download**: [Ollama for Windows](https://ollama.com/download)
- **Model Pull**: Once installed, open your terminal (Command Prompt or PowerShell) and pull the Llama 3 model by running:
  ```bash
  ollama pull llama3:8b
  ```

---

## 🛠️ Step-by-Step Installation using Python 3.11

Follow these instructions to clean your environment and perform a fresh, optimized GPU installation:

### Step 1: Clean Up Old Virtual Environments (If currently broken)
If you previously attempted to run the suite on Python 3.12/3.13/3.14:
1. Open Windows Control Panel -> **Uninstall a Program** and uninstall Python 3.12, 3.13, or 3.14.
2. Ensure **Python 3.11** is the only version active.
3. Open your workspace directory (`d:\AI-Auto-mation`) and **DELETE** the `.venv` folder. This ensures all CPU-only packages are completely cleared.

### Step 2: Launch the Auto-Installer
1. Double-click the **`run_lava.bat`** launcher file in the project folder.
2. The launcher will automatically:
   - Verify Python 3.11 is active.
   - Create a clean virtual environment (`.venv`).
   - Query your system's GPU capabilities and install **PyTorch with CUDA 12.1 acceleration** directly from the official wheel repository.
   - Install all required libraries (`pypdf` for offline documents, `transformers`, `diffusers`, `moviepy`, etc.).
   - Verify the cached Stable Diffusion, ControlNet, and Depth Anything model weights locally, ensuring **zero startup network downloads** once they are in place.

---

## 🚀 Running the Platform

1. Make sure your local **Ollama** service is running in your taskbar.
2. Double-click **`run_lava.bat`**.
3. Once the environment diagnostics finish, the FastAPI backend will boot and automatically open the **L.A.V.A. Control Dashboard** in your default web browser (`http://127.0.0.1:8000`).

---

## 🎬 Creative Features Walkthrough

### 📄 Doc-to-Video Workspace
- Navigate to the **📄 Doc-to-Video** tab in the top workspace toggle.
- Drag & drop a PDF or TXT file into the cyan glassmorphic zone.
- Select your target niche (Motivational, Fun Facts, Spooky Facts, etc.) and click **Generate**. The local Llama 3 model will summarize and draft the scenes for automated compilation.

### 🎨 CapCut-Style Subtitle Presets
Under the **Vocals Studio** panel, customize your subtitles with four high-impact styles:
- **Active 2-Line Dynamic Chunking**: Instead of displaying static full-sentence paragraphs, L.A.V.A. automatically splits the narration into dynamic 5-word chunks (maximum of 2 short lines in vertical mode). Subtitles are dynamically updated on screen in real-time as words are spoken, utilizing a **1.45x larger, highly-legible font size** positioned perfectly in the lower-middle area (`62%` vertical height) so they never overlap with the player timeline.
- **Classic Outline**: High-contrast, clean white text with dark outlines.
- **CapCut Pop (Dynamic Zoom)**: Animates active spoken words with a dynamic **1.25x scaling pop** and vertical float, mirroring professional short-form styling.
- **Neon Glow Outline**: Adds an aesthetic cyan/orange neon dropshadow glow for low-contrast backgrounds.
- **Retro Box Background**: Draws a translucent dark capsule behind the subtitles to maximize readability on highly detailed backdrops.

---

## 🧠 Managing the Brain: Adding Custom System Prompts

You can easily expand the scriptwriter's "brain" and add custom niches by following these two simple steps:

### Step 1: Add the Prompt to `config.py`
Open `config.py` and locate the `NICHE_TEMPLATES` dictionary. Add your custom system prompt as a new key-value pair:
```python
    "Marine Biology": (
        "You are an expert YouTube Shorts scriptwriter specializing in marine biology and viral storytelling. Your tone is energetic, fast-paced, and engaging. "
        "Create a script with 3 to 5 scenes about deep sea secrets, amazing ocean creatures, or viral marine biology events. "
        "Keep each scene's narration punchy, educational, and exciting (max 15 words per scene). "
        "Format the output strictly as a JSON object containing a 'scenes' array. Each element must contain: "
        "1. 'narration': The exciting marine biology narration sentence. "
        "2. 'visual_prompt': A breathtaking, highly detailed underwater image prompt..."
    )
```

### Step 2: Update the Dashboard Dropdown in `public/index.html`
Locate both `#niche` (for standard generation) and `#doc-niche` (for doc-to-video) `<select>` elements, and add your new option tag:
```html
<option value="Marine Biology">Marine Biology</option>
```

The system will dynamically load and execute your new specialized prompt immediately!

