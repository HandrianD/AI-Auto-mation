import os
import sys
import time
import shutil
import logging
import subprocess
import requests
from pathlib import Path

# Add project root to sys.path to allow importing config
sys.path.append(str(Path(__file__).resolve().parent.parent))

# Set up clean terminal styling
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

import config
BASE_DIR = config.BASE_DIR
OLLAMA_HOST = "http://localhost:11434"
DEFAULT_MODEL = "llama3:8b"

def find_ollama_path() -> str:
    """
    Locates the absolute path of the 'ollama.exe' executable.
    Tries standard environment PATH first, then scans the default local AppData directories.
    """
    # 1. Check current system PATH
    path = shutil.which("ollama")
    if path:
        return path
        
    # 2. Check default Windows LocalAppData installation folder
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    if local_app_data:
        default_dir_path = os.path.join(local_app_data, "Programs", "Ollama", "ollama.exe")
        if os.path.exists(default_dir_path):
            return default_dir_path
            
    # 3. Check Program Files fallback
    prog_files = os.environ.get("ProgramFiles", "C:\\Program Files")
    prog_files_path = os.path.join(prog_files, "Ollama", "ollama.exe")
    if os.path.exists(prog_files_path):
        return prog_files_path
        
    return None

def check_and_install_ollama() -> bool:
    """
    Main orchestrator for local LLM verification on Windows 10/11.
    Returns True if Ollama is ready and running with the model loaded.
    """
    print("\n" + "="*70)
    print("           L.A.V.A. LOCAL LLM DIAGNOSTICS & SETUP")
    print("="*70)
    
    # 1. Locate the absolute path of Ollama
    ollama_path = find_ollama_path()
    
    if not ollama_path:
        print("\n[!] Ollama was NOT found installed on this Windows system.")
        print("    L.A.V.A. will now download and launch the official installer for you.")
        print("    Please complete the installation popup that appears.")
        print("-"*70)
        
        installer_url = "https://ollama.com/download/OllamaSetup.exe"
        installer_path = BASE_DIR / "OllamaSetup.exe"
        
        try:
            print(f"Downloading Ollama Windows Installer (~320MB)...")
            response = requests.get(installer_url, stream=True)
            response.raise_for_status()
            
            # Show standard console progress bar
            total_size = int(response.headers.get('content-length', 0))
            downloaded = 0
            
            with open(installer_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        if total_size > 0:
                            percent = int(100 * downloaded / total_size)
                            # Draw simple progress bar
                            bar = '#' * (percent // 2) + '-' * (50 - percent // 2)
                            sys.stdout.write(f"\r[{bar}] {percent}% Completed")
                            sys.stdout.flush()
            print("\nDownload finished successfully!")
            
            # Run the installer blockingly
            print("Launching OllamaSetup.exe. Please complete the setup dialogue...")
            subprocess.run([str(installer_path)], shell=True, check=True)
            
            # Clean up installer file
            if installer_path.exists():
                os.remove(installer_path)
                
            # Scan again now that installation has finished
            ollama_path = find_ollama_path()
            if not ollama_path:
                raise FileNotFoundError("Ollama installation completed, but launcher could not find ollama.exe in default folders.")
                
            print("\n[+] Ollama Installation completed! Proceeding to boot...")
            
        except Exception as e:
            print(f"\n❌ Failed to automatically install Ollama: {e}")
            print("Please download and install it manually from https://ollama.com")
            return False
            
    else:
        print(f"[+] Ollama installation detected at: {ollama_path}")

    # 2. Check if Ollama service is running, start if offline
    if not is_ollama_running():
        print("[!] Ollama service is installed but currently offline.")
        print("    Booting local Ollama server in a background process...")
        try:
            # Start 'ollama serve' in background using absolute executable path
            subprocess.Popen(
                [ollama_path, "serve"], 
                stdout=subprocess.DEVNULL, 
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
            )
            
            # Poll for up to 15 seconds until server responds
            retries = 15
            while retries > 0:
                print(f"    Waiting for server response... ({retries}s remaining)")
                time.sleep(1)
                if is_ollama_running():
                    print("[+] Ollama server is now online and listening.")
                    break
                retries -= 1
                
            if retries == 0:
                raise TimeoutError("Ollama failed to start in a timely manner.")
                
        except Exception as e:
            print(f"❌ Failed to start background Ollama service: {e}")
            print("Please manually run the 'Ollama' app from your Start Menu.")
            return False
    else:
        print("[+] Ollama background service is running and active.")

    # 3. Check if the default LLM model is available, pull if missing
    try:
        if not is_model_installed(DEFAULT_MODEL):
            print(f"\n[!] Required model '{DEFAULT_MODEL}' is missing from local storage.")
            print(f"    L.A.V.A. will now download the model from the Ollama library.")
            print("    This requires a stable internet connection and runs fully automatically.")
            print("-"*70)
            
            pull_url = f"{OLLAMA_HOST}/api/pull"
            payload = {"name": DEFAULT_MODEL, "stream": True}
            
            response = requests.post(pull_url, json=payload, stream=True)
            response.raise_for_status()
            
            # Stream Ollama pull progress percentage in console
            for line in response.iter_lines():
                if line:
                    data = json_safe_load(line)
                    if data:
                        status = data.get("status", "")
                        total = data.get("total", 0)
                        completed = data.get("completed", 0)
                        
                        if total > 0:
                            percent = int(100 * completed / total)
                            bar = '#' * (percent // 2) + '-' * (50 - percent // 2)
                            sys.stdout.write(f"\r[{bar}] {percent}% Downloading {DEFAULT_MODEL}")
                            sys.stdout.flush()
                        else:
                            sys.stdout.write(f"\r* Status: {status}...")
                            sys.stdout.flush()
            print(f"\n[+] Successfully downloaded and loaded '{DEFAULT_MODEL}'!")
        else:
            print(f"[+] Required model '{DEFAULT_MODEL}' is loaded and ready for scripting.")
            
        print("="*70)
        print("           LOCAL LLM PIPELINE INTACT & READY!")
        print("="*70 + "\n")
        return True
        
    except Exception as e:
        print(f"\n❌ Error during model check/download: {e}")
        return False

def is_ollama_running() -> bool:
    """Helper to check if Ollama API port is responding."""
    try:
        res = requests.get(OLLAMA_HOST, timeout=2)
        return res.status_code == 200
    except requests.RequestException:
        return False

def is_model_installed(model_name: str) -> bool:
    """Queries Ollama API to see if the model has been downloaded."""
    try:
        res = requests.get(f"{OLLAMA_HOST}/api/tags", timeout=3)
        if res.status_code == 200:
            models_list = res.json().get("models", [])
            for m in models_list:
                # API returns e.g. "llama3:8b" or "llama3:latest"
                if m.get("name") == model_name or m.get("name").startswith(model_name.split(":")[0]):
                    return True
        return False
    except requests.RequestException:
        return False

def json_safe_load(byte_str: bytes) -> dict:
    """Decodes stream lines into dict safely."""
    try:
        import json
        return json.loads(byte_str.decode("utf-8"))
    except Exception:
        return None

def check_and_download_stable_diffusion() -> bool:
    """
    Checks if Stable Diffusion 1.5 weights are present in the Hugging Face cache.
    If they are missing, downloads them during the initial setup/install phase.
    """
    print("\n" + "="*70)
    print("      L.A.V.A. STABLE DIFFUSION WEIGHTS DIAGNOSTICS & SETUP")
    print("="*70)
    
    import config
    import torch
    
    model_id = config.SD_MODEL_ID
    print(f"[*] Checking local cache for '{model_id}'...")
    
    dtype = torch.float16 if torch.cuda.is_available() else torch.float32
    variant = "fp16" if torch.cuda.is_available() else None
    
    try:
        from diffusers import StableDiffusionPipeline
        # Try loading with local_files_only to verify cache robustly
        StableDiffusionPipeline.from_pretrained(
            model_id,
            torch_dtype=dtype,
            variant=variant,
            safety_checker=None,
            requires_safety_checker=False,
            low_cpu_mem_usage=True,
            local_files_only=True
        )
        print(f"[+] Stable Diffusion 1.5 weights are already cached and 100% ready!")
        print("="*70 + "\n")
        return True
    except Exception:
        # Not cached or cache corrupted, needs online check/download
        pass
        
    print(f"[!] Stable Diffusion weights are missing from your local cache.")
    print(f"    L.A.V.A. will now pre-download the ~4.27 GB model weights...")
    print(f"    This runs fully automatically and uses the accelerated Rust downloader.")
    print("-"*70)
    
    try:
        from diffusers import StableDiffusionPipeline
        # Download blockingly to cache the weights
        StableDiffusionPipeline.from_pretrained(
            model_id,
            torch_dtype=dtype,
            variant=variant,
            safety_checker=None,
            requires_safety_checker=False,
            low_cpu_mem_usage=True,
            local_files_only=False
        )
        print(f"\n[+] Successfully downloaded and cached Stable Diffusion 1.5!")
        print("="*70 + "\n")
        return True
    except Exception as e:
        print(f"\n❌ Error pre-downloading Stable Diffusion weights: {e}")
        print("Please check your internet connection. We will attempt to run anyway.")
        return False

def check_and_download_controlnet() -> bool:
    """
    Checks if ControlNet Canny weights are present in the Hugging Face cache.
    If they are missing, downloads them during the initial setup/install phase.
    """
    print("\n" + "="*70)
    print("      L.A.V.A. CONTROLNET CANNY WEIGHTS DIAGNOSTICS & SETUP")
    print("="*70)
    
    import torch
    model_id = "lllyasviel/sd-controlnet-canny"
    print(f"[*] Checking local cache for '{model_id}'...")
    
    dtype = torch.float16 if torch.cuda.is_available() else torch.float32
    # lllyasviel/sd-controlnet-canny does not have a fp16 variant on Hugging Face, so we must use None
    variant = None
    
    try:
        from diffusers import ControlNetModel
        # Check cache robustly
        ControlNetModel.from_pretrained(
            model_id,
            torch_dtype=dtype,
            variant=variant,
            low_cpu_mem_usage=True,
            local_files_only=True
        )
        print(f"[+] ControlNet Canny weights are already cached and 100% ready!")
        print("="*70 + "\n")
        return True
    except Exception:
        pass
        
    print(f"[!] ControlNet Canny weights are missing from your local cache.")
    print(f"    L.A.V.A. will now pre-download the ControlNet model weights...")
    print("-"*70)
    
    try:
        from diffusers import ControlNetModel
        ControlNetModel.from_pretrained(
            model_id,
            torch_dtype=dtype,
            variant=variant,
            low_cpu_mem_usage=True,
            local_files_only=False
        )
        print(f"\n[+] Successfully downloaded and cached ControlNet Canny!")
        print("="*70 + "\n")
        return True
    except Exception as e:
        print(f"\n❌ Error pre-downloading ControlNet weights: {e}")
        return False

def check_and_download_depth_model() -> bool:
    """
    Checks if the Depth Anything Small model is present in local cache, downloads it if missing.
    """
    print("\n" + "="*70)
    print("      L.A.V.A. 3D DEPTH ANYTHING MODEL DIAGNOSTICS & SETUP")
    print("="*70)
    
    model_id = "LiheYoung/depth-anything-small-hf"
    print(f"[*] Checking local cache for '{model_id}'...")
    
    try:
        from transformers import pipeline
        # Check cache robustly
        pipeline("depth-estimation", model=model_id, device=-1, local_files_only=True)
        print(f"[+] Depth Anything Small weights are already cached and 100% ready!")
        print("="*70 + "\n")
        return True
    except Exception:
        pass
        
    print(f"[!] Depth Anything Small weights are missing from your local cache.")
    print(f"    L.A.V.A. will now pre-download the Depth Anything model weights...")
    print("-"*70)
    
    try:
        from transformers import pipeline
        pipeline("depth-estimation", model=model_id, device=-1, local_files_only=False)
        print(f"\n[+] Successfully downloaded and cached Depth Anything Small!")
        print("="*70 + "\n")
        return True
    except Exception as e:
        print(f"\n❌ Error pre-downloading Depth Anything weights: {e}")
        return False

def check_and_download_rembg_model() -> bool:
    """
    Ensures that the u2net model for rembg is pre-downloaded.
    """
    print("\n" + "="*70)
    print("      L.A.V.A. REMBG BACKGROUND REMOVAL DIAGNOSTICS & SETUP")
    print("="*70)
    print("[*] Checking local u2net model for background removal...")
    
    # rembg stores its models in ~/.u2net/u2net.onnx
    user_home = Path.home()
    u2net_path = user_home / ".u2net" / "u2net.onnx"
    
    if u2net_path.exists():
        print("[+] u2net model is already downloaded and ready!")
        print("="*70 + "\n")
        return True
        
    print("[!] u2net model is missing. L.A.V.A. will now pre-download the model weights (~170MB)...")
    print("-"*70)
    
    try:
        from rembg import remove
        import numpy as np
        # Run a simple dummy background removal to force download
        dummy_img = np.zeros((100, 100, 3), dtype=np.uint8)
        remove(dummy_img)
        print("[+] Successfully pre-downloaded u2net model weights!")
        print("="*70 + "\n")
        return True
    except Exception as e:
        print(f"\n❌ Error downloading u2net model: {e}")
        return False

def check_and_install_playwright_browser() -> bool:
    """
    Ensures Playwright's Chromium browser is downloaded and installed.
    """
    print("\n" + "="*70)
    print("      L.A.V.A. PLAYWRIGHT BROWSER SYSTEM DIAGNOSTICS & SETUP")
    print("="*70)
    print("[*] Verifying browser installations...")
    
    try:
        venv_bin = Path(sys.executable).parent
        playwright_exe = venv_bin / "playwright.exe"
        
        if not playwright_exe.exists():
            cmd = [sys.executable, "-m", "playwright", "install", "chromium"]
        else:
            cmd = [str(playwright_exe), "install", "chromium"]
            
        print("Running Playwright chromium browser download...")
        subprocess.run(cmd, check=True)
        print("[+] Playwright Chromium browser is installed and ready!")
        print("="*70 + "\n")
        return True
    except Exception as e:
        print(f"\n❌ Playwright browser installation failed: {e}")
        return False

def check_and_download_ffmpeg() -> bool:
    """
    Ensures ffmpeg and ffprobe are available for yt-dlp partial segment downloading.
    """
    import urllib.request
    import zipfile
    
    print("\n" + "="*70)
    print("      L.A.V.A. FFMPEG DEPENDENCY DIAGNOSTICS & SETUP")
    print("="*70)
    
    bin_dir = BASE_DIR / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    
    if (bin_dir / "ffmpeg.exe").exists() and (bin_dir / "ffprobe.exe").exists():
        print("[+] ffmpeg and ffprobe are already installed and ready!")
        print("="*70 + "\n")
        return True
        
    print("[!] ffmpeg/ffprobe binaries are missing from your local bin/ folder.")
    print("[*] Downloading the latest official FFmpeg-Builds suite...")
    
    try:
        url = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
        zip_path = bin_dir / "ffmpeg.zip"
        urllib.request.urlretrieve(url, zip_path)
        
        print("[*] Extracting binaries...")
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            for file in zip_ref.namelist():
                if file.endswith("ffmpeg.exe"):
                    with open(bin_dir / "ffmpeg.exe", "wb") as f:
                        f.write(zip_ref.read(file))
                elif file.endswith("ffprobe.exe"):
                    with open(bin_dir / "ffprobe.exe", "wb") as f:
                        f.write(zip_ref.read(file))
        
        os.remove(zip_path)
        print("[+] Successfully downloaded and installed ffmpeg & ffprobe!")
        print("="*70 + "\n")
        return True
    except Exception as e:
        print(f"\n❌ FFmpeg download failed: {e}")
        return False

if __name__ == "__main__":
    ollama_ok = check_and_install_ollama()
    if ollama_ok:
        check_and_download_stable_diffusion()
        check_and_download_controlnet()
        check_and_download_depth_model()
        check_and_download_rembg_model()
        check_and_install_playwright_browser()
        check_and_download_ffmpeg()
