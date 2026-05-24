import os
import sys
import logging
from pathlib import Path
from typing import Dict, Any

# Add project root to sys.path to allow importing config when run directly
sys.path.append(str(Path(__file__).resolve().parent.parent))

# Suppress warnings
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

# Global pipeline instance to cache the model in memory
_KOKORO_PIPELINE = None

# Edge-TTS Premium Online Voice Mappings
EDGE_VOICE_MAP = {
    "edge-id-male": "id-ID-ArdiNeural",
    "edge-id-female": "id-ID-GiselaNeural",
    "edge-en-male": "en-US-GuyNeural",
    "edge-en-female": "en-US-AriaNeural"
}

def init_kokoro_pipeline():
    """
    Lazy initialization of the Kokoro Pipeline to save memory.
    Downloads the model files automatically on first run using the HuggingFace cache.
    """
    global _KOKORO_PIPELINE
    if _KOKORO_PIPELINE is not None:
        return _KOKORO_PIPELINE

    try:
        logging.info("Initializing Kokoro-82M TTS Pipeline...")
        from kokoro import KPipeline
        # Initialize pipeline for English ('a' = American, 'b' = British)
        _KOKORO_PIPELINE = KPipeline(lang_code='a')
        logging.info("Kokoro-82M TTS Engine successfully loaded.")
        return _KOKORO_PIPELINE
    except Exception as e:
        logging.warning(f"Could not load Kokoro-82M TTS Engine (expected if libraries or model are not fully installed): {e}")
        return None

def run_async(coro):
    """
    Helper function to run async coroutines safely from both synchronous and asynchronous threads.
    Perfect for FastAPI/Uvicorn running within an existing event loop.
    """
    import asyncio
    import concurrent.futures
    
    def run_in_thread():
        return asyncio.run(coro)
        
    with concurrent.futures.ThreadPoolExecutor() as executor:
        future = executor.submit(run_in_thread)
        return future.result()

def generate_edge_speech(text: str, output_path: str, voice_name: str, speed: float = 1.0) -> bool:
    """
    Generates high-fidelity online speech using Edge-TTS with adjustable speed.
    """
    import logging
    try:
        import edge_tts
        
        # Calculate percentage rate for Edge-TTS (e.g. speed=0.9 -> rate="-10%")
        rate_pct = int((speed - 1.0) * 100)
        rate_str = f"+{rate_pct}%" if rate_pct >= 0 else f"{rate_pct}%"
        
        logging.info(f"Generating Edge-TTS online speech with voice '{voice_name}' at rate '{rate_str}'...")
        
        async def _async_gen():
            communicate = edge_tts.Communicate(text, voice_name, rate=rate_str)
            await communicate.save(output_path)
            
        run_async(_async_gen())
        logging.info(f"Edge-TTS audio saved successfully to: {output_path}")
        return True
    except Exception as e:
        logging.error(f"Error during Edge-TTS generation: {e}")
        return False

def generate_speech(text: str, output_path: str, voice: str = "af_bella", speed: float = 1.0) -> bool:
    """
    Generates a voiceover wave file using Kokoro-82M on CPU, falling back to local Windows SAPI5 if unavailable.
    If an Edge-TTS voice is selected, generates using the online Edge-TTS premium pipeline.
    
    Args:
        text (str): The voiceover text to speak.
        output_path (str): Filepath to save the .wav/.mp3.
        voice (str): Speaker code (e.g., af_bella, edge-id-female, edge-id-male).
        speed (float): Playback speed.
    """
    # Create parent folder if missing
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    
    # Check if this is an Edge-TTS online premium voice request
    is_edge = False
    edge_voice_name = None
    
    if voice in EDGE_VOICE_MAP:
        is_edge = True
        edge_voice_name = EDGE_VOICE_MAP[voice]
    elif voice.startswith("edge-"):
        is_edge = True
        edge_voice_name = voice.replace("edge-", "")
        
    if is_edge:
        try:
            if generate_edge_speech(text, output_path, edge_voice_name, speed):
                return True
            logging.warning("Edge-TTS failed or returned false. Trying Kokoro local TTS fallback...")
        except Exception as e:
            logging.error(f"Edge-TTS exception: {e}. Trying Kokoro local TTS fallback...")
            
    # Try Kokoro next (or if Edge-TTS failed/was not requested)
    pipeline = init_kokoro_pipeline()
    if pipeline is not None:
        try:
            import soundfile as sf
            
            logging.info(f"Generating Kokoro TTS audio with voice '{voice}' at speed {speed}x...")
            # Kokoro returns a generator of (graphemes, phonemes, audio_array)
            generator = pipeline(text, voice=voice, speed=speed, split_pattern=r'\n+')
            
            full_audio = []
            for _, _, audio in generator:
                if audio is not None:
                    full_audio.append(audio)
            
            if full_audio:
                import numpy as np
                # Concatenate segments
                combined_audio = np.concatenate(full_audio)
                # Kokoro outputs at 24000 Hz sample rate
                sf.write(output_path, combined_audio, 24000)
                logging.info(f"Kokoro audio saved successfully to: {output_path}")
                return True
            else:
                logging.warning("Kokoro generator returned empty audio.")
        except Exception as e:
            logging.error(f"Error during Kokoro generation: {e}. Falling back to system TTS.")

    # Fallback to local Windows offline speech engine (pyttsx3)
    return generate_fallback_speech(text, output_path, speed)

def generate_fallback_speech(text: str, output_path: str, speed: float = 1.0) -> bool:
    """
    Local offline fallback using native Windows SAPI5 (zero installation size, zero VRAM).
    """
    logging.info("Executing local Windows offline TTS fallback...")
    try:
        import pyttsx3
        engine = pyttsx3.init()
        
        # Set speed
        rate = engine.getProperty('rate')
        engine.setProperty('rate', int(rate * speed))
        
        # Set voice (usually index 1 is a female voice, 0 is male in Windows)
        voices = engine.getProperty('voices')
        if len(voices) > 1:
            engine.setProperty('voice', voices[1].id)  # Female fallback
            
        # Save to file
        engine.save_to_file(text, output_path)
        engine.runAndWait()
        
        logging.info(f"Local fallback audio successfully saved to: {output_path}")
        return True
    except Exception as e:
        logging.error(f"Windows system TTS fallback also failed: {e}")
        
        # Super backup: Write an empty silences wave file to keep the timeline from breaking
        return create_dummy_audio(output_path)

def create_dummy_audio(output_path: str, duration: float = 3.0) -> bool:
    """
    Generates a silent audio file to prevent downstream compilation from crashing.
    """
    logging.warning("Generating absolute silence fallback audio.")
    try:
        import numpy as np
        import soundfile as sf
        sample_rate = 24000
        silent_samples = np.zeros(int(sample_rate * duration))
        sf.write(output_path, silent_samples, sample_rate)
        return True
    except Exception as e:
        logging.critical(f"Failed to generate even dummy audio: {e}")
        return False

if __name__ == "__main__":
    # Test TTS run
    import config
    test_path = str(config.OUTPUTS_DIR / "test_voice.wav")
    generate_speech("Hello! This is a test of your fully local audio voiceover pipeline.", test_path)
