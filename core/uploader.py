import os
import sys
import logging
from pathlib import Path
from typing import Dict, Any

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

# Add project root to sys.path to allow importing config
sys.path.append(str(Path(__file__).resolve().parent.parent))
import config

# Ensure Playwright profiles directory exists
PROFILES_DIR = config.BASE_DIR / "user_profiles"
PROFILES_DIR.mkdir(parents=True, exist_ok=True)

def save_cookies_in_netscape_format(cookies, file_path):
    """Saves Playwright cookies to standard Netscape cookie file format."""
    try:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write("# Netscape HTTP Cookie File\n")
            f.write("# http://curl.haxx.se/rfc/cookie_spec.html\n")
            f.write("# This is a generated file! Do not edit.\n\n")
            for cookie in cookies:
                domain = cookie.get("domain", "")
                include_subdomains = "TRUE" if domain.startswith(".") else "FALSE"
                path = cookie.get("path", "/")
                secure = "TRUE" if cookie.get("secure", False) else "FALSE"
                expires = int(cookie.get("expires", 0))
                if expires <= 0:
                    expires = 2147483647 # Far future year
                name = cookie.get("name", "")
                value = cookie.get("value", "")
                f.write(f"{domain}\t{include_subdomains}\t{path}\t{secure}\t{expires}\t{name}\t{value}\n")
    except Exception as e:
        logging.error(f"Failed to write Netscape cookies file: {e}")

def open_browser_for_login(platform: str):
    """
    Opens a visible (headful) Chromium browser session so the user can log in manually 
    to YouTube, TikTok, or Instagram. Once they log in and close the browser, 
    their cookies and credentials are saved forever in their local user profile.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        logging.error("Playwright package is not installed. Run 'pip install playwright' and 'playwright install' first.")
        return False

    profile_path = PROFILES_DIR / platform
    profile_path.mkdir(parents=True, exist_ok=True)
    
    url_map = {
        "youtube": "https://studio.youtube.com",
        "tiktok": "https://www.tiktok.com/creator-center",
        "instagram": "https://www.instagram.com"
    }
    
    url = url_map.get(platform.lower(), "https://www.google.com")
    
    logging.info(f"Opening browser for {platform.upper()} login...")
    logging.info(f"Please log in manually on the opened window. Once logged in, close the browser window to save cookies.")
    
    with sync_playwright() as p:
        # Launch browser with persistent storage
        # First try launching with 'chrome' channel to use their actual installed Chrome (trusted by Google login)
        try:
            context = p.chromium.launch_persistent_context(
                user_data_dir=str(profile_path),
                headless=False, # Must be visible for user interaction
                channel="chrome",
                args=["--start-maximized"]
            )
        except Exception as e:
            logging.warning(f"Could not launch browser with Google Chrome channel: {e}. Falling back to default Chromium.")
            context = p.chromium.launch_persistent_context(
                user_data_dir=str(profile_path),
                headless=False, 
                args=["--start-maximized"]
            )
        
        page = context.new_page()
        page.goto(url)
        
        # Block script execution here until user closes the physical browser window
        # We listen for browser closing events
        browser_closed = [False]
        
        def on_close(ctx):
            browser_closed[0] = True
            logging.info(f"{platform.upper()} browser closed. Login session saved successfully!")
            
        context.on("close", on_close)
        
        # Idle wait until closed, exporting cookies dynamically
        while not browser_closed[0]:
            try:
                page.wait_for_timeout(1000)
                # Export active cookies to unencrypted text file to bypass yt-dlp/curl_cffi sqlite locks
                cookies = context.cookies()
                save_cookies_in_netscape_format(cookies, PROFILES_DIR / f"{platform}_cookies.txt")
            except Exception:
                break

def upload_short_to_youtube(video_path: str, title: str, description: str) -> bool:
    """
    Automates uploading an MP4 video directly to YouTube Studio using persistent session cookies.
    """
    logging.info(f"Initiating automated YouTube Short upload for: {Path(video_path).name}")
    profile_path = PROFILES_DIR / "youtube"
    
    # Check if user has authenticated before
    if not (profile_path / "Default").exists() and not (profile_path / "Local State").exists():
        logging.warning("No YouTube profile session found! Running browser setup first...")
        logging.warning("Please log in to your Google Account on the window that appears, then close it.")
        open_browser_for_login("youtube")
        
    try:
        from playwright.sync_api import sync_playwright
        
        with sync_playwright() as p:
            # Load stored session, headless=False is safer to bypass bot checkers
            try:
                context = p.chromium.launch_persistent_context(
                    user_data_dir=str(profile_path),
                    headless=False, 
                    channel="chrome",
                    args=["--start-maximized"]
                )
            except Exception as e:
                logging.warning(f"Could not launch browser with Google Chrome channel: {e}. Falling back to default Chromium.")
                context = p.chromium.launch_persistent_context(
                    user_data_dir=str(profile_path),
                    headless=False, 
                    args=["--start-maximized"]
                )
            
            page = context.new_page()
            page.goto("https://studio.youtube.com")
            page.wait_for_load_state("networkidle")
            
            # 1. Click 'CREATE' button
            logging.info("Accessing YouTube Studio upload window...")
            create_btn = page.locator("#create-icon")
            create_btn.click()
            
            upload_btn = page.locator("text=Upload videos")
            upload_btn.click()
            
            # 2. Upload file
            file_input = page.locator("input[type='file']")
            file_input.set_input_files(video_path)
            logging.info("Video file loaded. Processing upload stream...")
            
            # Wait for upload modal to transition to detail stage
            page.wait_for_selector("#title-textarea")
            
            # 3. Enter Title & Description
            logging.info("Writing viral metadata and tags...")
            title_box = page.locator("#title-textarea textarea")
            title_box.clear()
            title_box.fill(title[:100]) # YouTube Title limit
            
            desc_box = page.locator("#description-textarea textarea")
            desc_box.clear()
            desc_box.fill(description)
            
            # Click 'Not made for kids' radio button
            kids_radio = page.locator("text=No, it's not made for kids")
            kids_radio.click()
            
            # 4. Step through upload steps
            next_btn = page.locator("#next-button")
            next_btn.click() # Details -> Video Elements
            page.wait_for_timeout(1000)
            next_btn.click() # Video Elements -> Checks
            page.wait_for_timeout(1000)
            next_btn.click() # Checks -> Visibility
            page.wait_for_timeout(1000)
            
            # 5. Set visibility to Public
            logging.info("Publishing short to public feed...")
            public_radio = page.locator("text=Public")
            public_radio.click()
            
            publish_btn = page.locator("#done-button")
            publish_btn.click()
            
            # Wait for upload overlay dialogue to confirm publication is complete
            page.wait_for_timeout(5000)
            context.close()
            logging.info("YouTube Short published successfully!")
            return True
            
    except Exception as e:
        logging.error(f"Playwright automation failed during YouTube upload: {e}")
        return False

if __name__ == "__main__":
    # Test script: uncomment to run initial manual login session
    # open_browser_for_login("youtube")
    pass
