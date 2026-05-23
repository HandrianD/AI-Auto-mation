import json
import requests
import logging
from typing import Dict, Any, List
import config

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

def generate_script(idea: str, niche: str, model: str = None, subject_animation: str = "None") -> Dict[str, Any]:
    """
    Connects to local Ollama to generate a viral vertical short video script in JSON format.
    """
    model_name = model or config.OLLAMA_MODEL
    url = f"{config.OLLAMA_HOST}/api/chat"
    
    # Retrieve preconfigured template or fallback to general default
    system_prompt = config.NICHE_TEMPLATES.get(
        niche, 
        config.NICHE_TEMPLATES["Fun Facts"]
    )
    
    if subject_animation and subject_animation != "None":
        system_prompt += (
            " CRITICAL REQUIREMENT: Since this video uses dynamic subject-layer animation, you MUST design the "
            "visual prompt to focus on a SINGLE, highly distinct, and clear central subject in the foreground "
            "(e.g., 'a single vibrant orange clownfish swimming in a colorful coral reef' or 'a single majestic warrior standing on a mountain peak' "
            "instead of a messy crowd or general scenery). Ensure the subject is prominent, clear, and has sharp boundaries so it can be cleanly isolated for motion effects."
        )
    
    user_prompt = f"Write a video script about this topic/idea: '{idea}'. Follow the formatting rules strictly."
    
    payload = {
        "model": model_name,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        "stream": False,
        "format": "json"  # Native Ollama JSON enforcement
    }
    
    logging.info(f"Connecting to local Ollama ({model_name}) for script generation...")
    try:
        response = requests.post(url, json=payload, timeout=60)
        response.raise_for_status()
        
        result = response.json()
        content = result.get("message", {}).get("content", "").strip()
        
        # Parse the output
        script_data = json.loads(content)
        
        # Validation checks
        if "scenes" not in script_data or not isinstance(script_data["scenes"], list):
            raise ValueError("Ollama did not return a valid 'scenes' list in the JSON object.")
            
        logging.info(f"Successfully generated script with {len(script_data['scenes'])} scenes.")
        return script_data
        
    except requests.exceptions.RequestException as e:
        logging.error(f"Failed to connect to local Ollama at {config.OLLAMA_HOST}: {e}")
        return get_fallback_script(idea)
    except (json.JSONDecodeError, ValueError) as e:
        logging.error(f"Ollama returned invalid JSON or invalid script format: {e}")
        # Try to parse or fallback
        return get_fallback_script(idea)

def get_fallback_script(idea: str) -> Dict[str, Any]:
    """
    Provide a robust local fallback script in case Ollama is offline or returns error.
    Ensures the pipeline does not completely crash.
    """
    logging.info("Generating a default fallback script for local execution stability.")
    return {
        "scenes": [
            {
                "narration": f"Have you ever wondered about {idea}? It is a subject of fascinating discovery.",
                "visual_prompt": f"Stunning, abstract concept art representing {idea}, dramatic cinematic lighting, volumetric smoke, photorealistic, 8k"
            },
            {
                "narration": "Many legends and facts surround this topic, sparking endless curiosity across generations.",
                "visual_prompt": f"Mysterious open book showing cosmic particles of {idea}, photorealistic, magical glow, 8k"
            },
            {
                "narration": f"But the most amazing part is how {idea} shapes our understanding of the universe today.",
                "visual_prompt": f"Wide angle future cityscape reflecting the energy of {idea}, cinematic lighting, photorealistic, 8k"
            }
        ]
    }

if __name__ == "__main__":
    # Test local generation if Ollama is running
    print(generate_script("why space is terrifyingly huge", "Spooky Facts"))
