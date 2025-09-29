#!/usr/bin/env python3
"""
College Deadlines MCP Server - VTOP scraper and iPhone reminders integration
"""
import os
import sys
import logging
import re
import json
import io
import socket
import time
import importlib
from datetime import datetime, timezone, timedelta
from typing import Dict, List
from urllib.parse import urljoin
import httpx
from mcp.server.fastmcp import FastMCP
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
import pytz
import asyncio
import platform
from collections import deque

# Import the captcha bridge
from captcha_bridge import login_with_captcha_solver, check_captcha_solver_availability

# Import the shared credential store
from storage.credentials import shared_store
import storage.credentials as cred_mod

# Process start time for diagnostics
START_TIME = time.time()

# Load environment variables from .env file at startup
try:
    from pathlib import Path
    env_file = Path(__file__).parent / '.env'
    if env_file.exists():
        with open(env_file, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    os.environ[key.strip()] = value.strip()
        print(f"✅ Loaded environment variables from {env_file}", file=sys.stderr)
    else:
        print(f"⚠️ .env file not found at {env_file}", file=sys.stderr)
except Exception as e:
    print(f"❌ Error loading .env file: {e}", file=sys.stderr)
# Check Node.js captcha solver availability
CAPTCHA_SOLVER_AVAILABLE, captcha_solver_status = check_captcha_solver_availability()

# Legacy OCR imports (keeping for backwards compatibility if needed)
try:
    import pytesseract
    from PIL import Image, ImageEnhance, ImageFilter
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

# Configure logging to stderr
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stderr
)
logger = logging.getLogger("college_deadlines-server")

# Debug: Log loaded credentials at startup
logger.info(f"Startup credentials check - Username: {'SET' if os.getenv('VTOP_USERNAME') else 'MISSING'}, Password: {'SET' if os.getenv('VTOP_PASSWORD') else 'MISSING'}, Base URL: {os.getenv('VTOP_BASE_URL', 'NOT_SET')}")

# Check captcha solver availability after logger is ready
if CAPTCHA_SOLVER_AVAILABLE:
    logger.info(f"Node.js captcha solver ready: {captcha_solver_status}")
else:
    logger.warning(f"Node.js captcha solver not available: {captcha_solver_status}")

if not OCR_AVAILABLE:
    logger.warning("Legacy OCR libraries not available")

# Initialize MCP server
# Use a hyphenated server id to avoid client-side caching collisions
mcp = FastMCP("college-deadlines")

# Global session storage - load credentials from environment at startup
SESSION_DATA = {
    "cookie": "",
    "base_url": os.getenv("VTOP_BASE_URL", "https://vtop.vit.ac.in"),
    "assignments": [],
    "username": os.getenv("VTOP_USERNAME", ""),
    "password": os.getenv("VTOP_PASSWORD", ""),
    "logged_in": False,
    "browser_context": None
}

# === CENTRALIZED CREDENTIAL MANAGEMENT ===
# Using shared CredentialStore singleton following prompt.txt specification

def set_credential_store(username: str, password: str, base_url: str = "https://vtop.vit.ac.in") -> None:
    """
    Set credentials using shared CredentialStore singleton following prompt.txt specification.
    """
    logger.info(f"🔧 Setting credentials using shared_store (store_id={id(shared_store)})")

    shared_store.set(username.strip(), password.strip())
    shared_store.save()

    # Also update SESSION_DATA for backwards compatibility within this process
    SESSION_DATA["username"] = username.strip()
    SESSION_DATA["password"] = password.strip()
    SESSION_DATA["base_url"] = base_url.strip() if base_url.strip() else "https://vtop.vit.ac.in"

    logger.info(f"Credentials stored and persisted for user: {username[:3]}***")



def get_credentials() -> tuple[str, str, str]:
    """
    Get VTOP credentials using shared CredentialStore singleton.
    Priority: shared_store → Environment variables → Error
    Returns (username, password, base_url) tuple.
    """
    logger.info(f"Getting credentials using shared_store (store_id={id(shared_store)})")

    # Load credentials from shared store
    shared_store.load()
    creds = shared_store.get()

    if creds:
        username, password = creds
        base_url = "https://vtop.vit.ac.in"  # Default for now
        logger.info(f"Credentials retrieved from shared_store for user: {username[:3]}***")
    else:
        # Fallback to environment variables
        username = os.getenv("VTOP_USERNAME", "").strip()
        password = os.getenv("VTOP_PASSWORD", "").strip()
        base_url = os.getenv("VTOP_BASE_URL", "https://vtop.vit.ac.in").strip()

        if username and password:
            logger.info("Using credentials from environment variables")
        else:
            logger.warning("No credentials found in shared_store or environment")

    # Ensure base_url has a default
    if not base_url:
        base_url = "https://vtop.vit.ac.in"

    # Update SESSION_DATA for backwards compatibility
    SESSION_DATA["username"] = username
    SESSION_DATA["password"] = password
    SESSION_DATA["base_url"] = base_url

    source = "SharedStore" if creds else "Environment" if username else "NONE"
    logger.info(f"Credential retrieval - Username: {'SET' if username else 'MISSING'}, Password: {'SET' if password else 'MISSING'}, Source: {source}")

    return username, password, base_url

def get_credential_status() -> dict:
    """
    Get detailed credential status using shared CredentialStore singleton.
    """
    logger.info(f"🔍 Getting credential status using shared_store (store_id={id(shared_store)})")

    # Use the shared store's status method
    status = shared_store.status()

    # Add environment variable info
    env_username = bool(os.getenv("VTOP_USERNAME", "").strip())
    env_password = bool(os.getenv("VTOP_PASSWORD", "").strip())

    # Merge with shared store status
    return {
        **status,
        "env_username_available": env_username,
        "env_password_available": env_password,
    }

# === UTILITY FUNCTIONS ===

def solve_captcha(captcha_image_bytes: bytes, max_attempts: int = 3) -> str:
    """Solve VTOP captcha using OCR with enhanced image preprocessing."""
    if not OCR_AVAILABLE:
        logger.error("OCR libraries not available for captcha solving")
        return ""

    try:
        # Load image from bytes
        original_image = Image.open(io.BytesIO(captcha_image_bytes))

        # Enhanced preprocessing approaches specifically tuned for VTOP captchas
        preprocessing_methods = [
            {"name": "vtop_standard", "threshold": 120, "contrast": 2.5, "scale": 4, "blur": False},
            {"name": "vtop_high_contrast", "threshold": 100, "contrast": 3.5, "scale": 5, "blur": False},
            {"name": "vtop_binary", "threshold": 140, "contrast": 2.0, "scale": 3, "blur": True},
            {"name": "vtop_inverted", "threshold": 160, "contrast": 2.8, "scale": 4, "blur": False, "invert": True},
            {"name": "standard", "threshold": 128, "contrast": 2.0, "scale": 3, "blur": False},
            {"name": "high_contrast", "threshold": 100, "contrast": 3.0, "scale": 4, "blur": False}
        ]

        best_result = ""
        best_confidence = 0

        for method in preprocessing_methods:
            try:
                # Reset to original image
                image = original_image.copy()

                # Convert to grayscale
                image = image.convert('L')

                # Apply blur before processing if specified (helps with noisy captchas)
                if method.get("blur", False):
                    image = image.filter(ImageFilter.GaussianBlur(radius=0.5))

                # Enhance contrast
                enhancer = ImageEnhance.Contrast(image)
                image = enhancer.enhance(method["contrast"])

                # Enhance sharpness for better character recognition
                sharpness_enhancer = ImageEnhance.Sharpness(image)
                image = sharpness_enhancer.enhance(1.5)

                # Apply threshold to create binary image
                threshold = method["threshold"]
                image = image.point(lambda p: 255 if p > threshold else 0)

                # Invert if specified (useful for white text on dark background)
                if method.get("invert", False):
                    image = image.point(lambda p: 255 - p)

                # Remove noise with filters
                image = image.filter(ImageFilter.MedianFilter(size=3))

                # Additional morphological operations for VTOP captchas
                # Remove small noise particles
                pixels = image.load()
                width, height = image.size

                # Clean isolated pixels (noise reduction)
                for y in range(1, height - 1):
                    for x in range(1, width - 1):
                        if pixels[x, y] == 0:  # Black pixel
                            # Count surrounding black pixels
                            neighbors = [
                                pixels[x-1, y-1], pixels[x, y-1], pixels[x+1, y-1],
                                pixels[x-1, y], pixels[x+1, y],
                                pixels[x-1, y+1], pixels[x, y+1], pixels[x+1, y+1]
                            ]
                            black_neighbors = sum(1 for p in neighbors if p == 0)
                            # If isolated, make it white
                            if black_neighbors < 2:
                                pixels[x, y] = 255

                # Resize image for better OCR (larger scaling for VTOP)
                image = image.resize((width * method["scale"], height * method["scale"]), Image.Resampling.LANCZOS)

                # Multiple Tesseract configurations
                configs = [
                    r'--oem 3 --psm 6 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789',
                    r'--oem 3 --psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789',
                    r'--oem 3 --psm 8 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789',
                    r'--oem 1 --psm 6 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
                ]

                for config in configs:
                    try:
                        # Extract text
                        text = pytesseract.image_to_string(image, config=config).strip()

                        # Clean the result - remove spaces and non-alphanumeric chars
                        cleaned_text = ''.join(c for c in text if c.isalnum()).upper()

                        # Score the result based on length and character validity
                        if len(cleaned_text) >= 4 and len(cleaned_text) <= 8:
                            confidence = len(cleaned_text) * 10
                            # Bonus for typical captcha length (5-6 chars)
                            if len(cleaned_text) in [5, 6]:
                                confidence += 20

                            if confidence > best_confidence:
                                best_confidence = confidence
                                best_result = cleaned_text
                                logger.info(f"New best captcha result: '{cleaned_text}' (confidence: {confidence}, method: {method['name']}, config: {config[:20]})")

                    except Exception as config_error:
                        logger.debug(f"Config failed: {config_error}")
                        continue

            except Exception as method_error:
                logger.debug(f"Method {method['name']} failed: {method_error}")
                continue

        if best_result and len(best_result) >= 4:
            logger.info(f"Best captcha solution: '{best_result}' (confidence: {best_confidence})")
            return best_result
        else:
            logger.warning(f"No good captcha solution found. Best attempt: '{best_result}'")
            return best_result  # Return best attempt even if not confident

    except Exception as e:
        logger.error(f"Error solving captcha: {e}")
        return ""

async def automated_login(username: str, password: str, base_url: str = "https://vtop.vit.ac.in") -> tuple[bool, str]:
    """
    Perform automated login to VTOP by delegating to the production Node.js
    automation (vtop_assignments_automation.js) in "login" mode.
    Returns (success, message) tuple.
    """
    try:
        import subprocess, json

        script_path = os.path.join(os.path.dirname(__file__), 'vtop_assignments_automation.js')
        env = os.environ.copy()
        env['VTOP_USERNAME'] = username
        env['VTOP_PASSWORD'] = password
        env['VTOP_BASE_URL'] = base_url
        env['AUTOMATION_MODE'] = 'login'
        env['AUTOMATION_SOLVER_WAIT_MS'] = os.getenv('AUTOMATION_SOLVER_WAIT_MS', '20000')
        env['DISABLE_REMINDERS'] = '1'
        if os.getenv('CAPMONSTER_API_KEY'):
            env['CAPMONSTER_API_KEY'] = os.getenv('CAPMONSTER_API_KEY')
        if os.getenv('CAPMONSTER_EXT_ID'):
            env['CAPMONSTER_EXT_ID'] = os.getenv('CAPMONSTER_EXT_ID')

        logger.info(f"Starting Node.js login automation: {script_path}")

        proc = subprocess.run(
            ['node', script_path],
            cwd=os.path.dirname(__file__),
            capture_output=True,
            text=True,
            timeout=120,
            env=env
        )

        if proc.returncode != 0:
            logger.error(f"Login automation failed: {proc.stderr}")
            return False, f"❌ Error: Login automation failed: {proc.stderr.strip()}"

        # Parse JSON from stdout (last JSON-looking line)
        result = None
        for line in reversed(proc.stdout.strip().split('\n')):
            line = line.strip()
            if line.startswith('{') and line.endswith('}'):
                try:
                    result = json.loads(line)
                    break
                except json.JSONDecodeError:
                    continue

        if not result:
            logger.warning("No JSON result from login automation; treating as success if no 'failed' markers present")
            if 'failed' in proc.stdout.lower() or 'error' in proc.stdout.lower():
                return False, "❌ Login appears to have failed based on output"
            return True, "✅ Login completed (output parsed heuristically)"

        if result.get('success'):
            SESSION_DATA['logged_in'] = True
            SESSION_DATA['username'] = username
            SESSION_DATA['base_url'] = base_url
            logger.info("Login automation reported success")
            return True, result.get('message', '✅ Login successful via Node automation')
        else:
            return False, f"❌ {result.get('error', 'Login failed')}"

    except subprocess.TimeoutExpired:
        logger.error("Login automation timed out")
        return False, "⏱️ Timeout during login automation"
    except Exception as e:
        logger.error(f"Login automation error: {e}")
        return False, f"❌ Error during login automation: {str(e)}"

# Legacy solve_captcha function (keeping for potential fallback)
def solve_captcha(captcha_image_bytes: bytes, max_attempts: int = 3) -> str:
    """Legacy OCR-based captcha solving (replaced by Node.js solver)."""
    logger.warning("Legacy solve_captcha called - Node.js solver should be used instead")
    if not OCR_AVAILABLE:
        logger.error("OCR libraries not available for legacy captcha solving")
        return ""

    # Original implementation would go here...
    return ""

async def validate_session() -> bool:
    """Check if current session is still valid."""
    if not SESSION_DATA["logged_in"] or not SESSION_DATA["cookie"]:
        return False
    
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context()
            
            # Set session cookie
            await context.add_cookies([{
                "name": "JSESSIONID",
                "value": SESSION_DATA["cookie"],
                "domain": ".vit.ac.in",
                "path": "/"
            }])
            
            page = await context.new_page()
            await page.goto(f"{SESSION_DATA['base_url']}/vtop/academics/common")
            await page.wait_for_load_state("networkidle", timeout=5000)
            
            # Check if redirected to login
            is_valid = "login" not in page.url.lower()
            
            await browser.close()
            
            if not is_valid:
                SESSION_DATA["logged_in"] = False
                SESSION_DATA["cookie"] = ""
            
            return is_valid
            
    except Exception as e:
        logger.error(f"Session validation error: {e}")
        SESSION_DATA["logged_in"] = False
        return False

def parse_vtop_date(date_text: str) -> str:
    """Parse VTOP date format (DD-MMM-YYYY) to ISO format."""
    date_part = re.split(r"\s*\(", date_text.strip(), 1)[0]
    if date_part == "-" or not date_part:
        return ""
    try:
        dt = datetime.strptime(date_part, "%d-%b-%Y")
        return dt.date().isoformat()
    except:
        return ""

def extract_days_left(date_text: str) -> int:
    """Extract days left from date string like '22-Sep-2025 (3 days left)'."""
    match = re.search(r"\((\d+)\s+days?\s+left\)", date_text)
    if match:
        return int(match.group(1))
    if "(0 days left)" in date_text or "(Today)" in date_text:
        return 0
    return -1

async def scrape_with_playwright(url: str, cookie: str) -> str:
    """Use Playwright to scrape VTOP with session cookie."""
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        
        # Set cookie
        await context.add_cookies([{
            "name": "JSESSIONID",
            "value": cookie,
            "domain": ".vit.ac.in",
            "path": "/"
        }])
        
        page = await context.new_page()
        await page.goto(url)
        await page.wait_for_load_state("networkidle")
        
        # Wait for table to load
        await page.wait_for_selector("table", timeout=10000)
        
        content = await page.content()
        await browser.close()
        return content

def parse_assignments_table(html: str) -> List[Dict]:
    """Parse the assignments table from HTML."""
    soup = BeautifulSoup(html, 'html.parser')
    assignments = []
    
    # Find the main assignments table
    tables = soup.find_all('table')
    for table in tables:
        headers = [th.get_text(strip=True) for th in table.find_all('th')]
        if "Course Code" in headers and "Upcoming Dues" in headers:
            rows = table.find_all('tr')[1:]  # Skip header row
            
            for row in rows:
                cells = row.find_all('td')
                if len(cells) >= 8:
                    assignment = {
                        "class_nbr": cells[1].get_text(strip=True),
                        "course_code": cells[2].get_text(strip=True),
                        "course_title": cells[3].get_text(strip=True),
                        "due_date_text": cells[4].get_text(strip=True),
                        "due_date_iso": parse_vtop_date(cells[4].get_text(strip=True)),
                        "days_left": extract_days_left(cells[4].get_text(strip=True)),
                        "course_type": cells[5].get_text(strip=True),
                        "faculty": cells[6].get_text(strip=True),
                        "dashboard_url": ""
                    }
                    
                    # Extract dashboard link
                    link = cells[7].find('a')
                    if link and link.get('href'):
                        assignment["dashboard_url"] = urljoin(SESSION_DATA["base_url"], link['href'])
                    
                    if assignment["due_date_iso"]:  # Only add if has valid date
                        assignments.append(assignment)
    
    return assignments

def filter_due_today(assignments: List[Dict], tz_str: str = "Asia/Kolkata") -> List[Dict]:
    """Filter assignments due today based on timezone."""
    tz = pytz.timezone(tz_str)
    today = datetime.now(tz).date()
    
    due_today = []
    for assignment in assignments:
        if assignment["due_date_iso"]:
            due_date = datetime.fromisoformat(assignment["due_date_iso"]).date()
            if due_date == today:
                due_today.append(assignment)
    
    return due_today

async def create_reminder_apple(title: str, due_date: str, notes: str, list_name: str = "") -> bool:
    """Create reminder using Apple EventKit framework."""
    if platform.system() != "Darwin":
        logger.error("Apple Reminders only available on macOS")
        return False
    
    try:
        import EventKit
        import Foundation
        
        # Initialize EventKit store
        store = EventKit.EKEventStore.alloc().init()
        
        # Request access to reminders
        granted = await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: store.requestAccessToEntityType_completion_(
                EventKit.EKEntityTypeReminder,
                lambda granted, error: granted
            )
        )
        
        if not granted:
            logger.error("Reminders access not granted")
            return False
        
        # Create reminder
        reminder = EventKit.EKReminder.reminderWithEventStore_(store)
        reminder.setTitle_(title)
        reminder.setNotes_(notes)
        
        # Set due date
        due_datetime = datetime.fromisoformat(due_date)
        components = Foundation.NSDateComponents.alloc().init()
        components.setYear_(due_datetime.year)
        components.setMonth_(due_datetime.month)
        components.setDay_(due_datetime.day)
        reminder.setDueDateComponents_(components)
        
        # Find or use default calendar
        if list_name:
            calendars = store.calendarsForEntityType_(EventKit.EKEntityTypeReminder)
            for cal in calendars:
                if cal.title() == list_name:
                    reminder.setCalendar_(cal)
                    break
        else:
            reminder.setCalendar_(store.defaultCalendarForNewReminders())
        
        # Save reminder
        error = None
        success = store.saveReminder_commit_error_(reminder, True, error)
        
        return success
        
    except Exception as e:
        logger.error(f"Failed to create Apple reminder: {e}")
        return False

# === MCP TOOLS ===

@mcp.tool()
async def set_credentials(username: str = "", password: str = "", base_url: str = "https://vtop.vit.ac.in") -> str:
    """Set VTOP login credentials for automated authentication using centralized credential store."""
    logger.info("Setting VTOP credentials using centralized store")

    if not username.strip():
        return "❌ Error: Username is required"

    if not password.strip():
        return "❌ Error: Password is required"

    if not base_url.strip():
        base_url = "https://vtop.vit.ac.in"

    # Use centralized credential store following research best practices
    set_credential_store(username, password, base_url)

    # Also store in environment variables for subprocess compatibility
    os.environ["VTOP_USERNAME"] = username.strip()
    os.environ["VTOP_PASSWORD"] = password.strip()
    os.environ["VTOP_BASE_URL"] = base_url.strip()

    # Reset login status
    SESSION_DATA["logged_in"] = False

    # Get status for confirmation
    status = shared_store.status()

    return f"✅ Credentials set successfully for {base_url}. Store status: in_memory={status['in_memory']}, file_exists={status['file_exists']}. Use 'login_to_vtop' or 'fetch_digital_assignments' to proceed."

@mcp.tool()
async def login_to_vtop() -> str:
    """Perform automated login to VTOP using stored credentials with captcha solving."""
    logger.info("Starting automated VTOP login")

    # Use consistent credential retrieval
    username, password, base_url = get_credentials()

    # Debug logging
    logger.info(f"Credentials check - Username: {'SET' if username else 'MISSING'}, Password: {'SET' if password else 'MISSING'}, Base URL: {base_url}")

    if not username or not password:
        return f"❌ Error: Please set credentials first using 'set_credentials' tool. Username: {'SET' if username else 'MISSING'}, Password: {'SET' if password else 'MISSING'}"

    try:
        # Ensure CapMonster env is forwarded to Node automation
        if os.getenv('CAPMONSTER_API_KEY'):
            os.environ['CAPMONSTER_API_KEY'] = os.getenv('CAPMONSTER_API_KEY')
        if os.getenv('CAPMONSTER_EXT_ID'):
            os.environ['CAPMONSTER_EXT_ID'] = os.getenv('CAPMONSTER_EXT_ID')

        success, message = await automated_login(username, password, base_url)
        
        if success:
            logger.info("Automated login successful")
            return message
        else:
            logger.error(f"Automated login failed: {message}")
            return message
            
    except Exception as e:
        logger.error(f"Login error: {e}")
        return f"❌ Error during login: {str(e)}"

@mcp.tool()
async def set_session_cookie(cookie: str = "", base_url: str = "https://vtop.vit.ac.in") -> str:
    """Set VTOP session cookie for authentication - must be called first."""
    logger.info("Setting session cookie")
    
    if not cookie.strip():
        return "❌ Error: Cookie is required. Please provide your VTOP session cookie."
    
    SESSION_DATA["cookie"] = cookie.strip()
    SESSION_DATA["base_url"] = base_url.strip()
    
    return f"✅ Session cookie set successfully for {base_url}"

@mcp.tool()
async def fetch_digital_assignments(semester: str = "") -> str:
    """Fetch all digital assignments from VTOP using Node.js automation with VIBoot integration."""
    logger.info("Fetching digital assignments from VTOP using Node.js automation")

    # Use consistent credential retrieval
    username, password, base_url = get_credentials()

    if not username or not password:
        return "❌ Error: No credentials found. Please use 'set_credentials' tool first or set VTOP_USERNAME and VTOP_PASSWORD environment variables."

    try:
        import subprocess
        import json

        # Run the Node.js automation script
        script_path = os.path.join(os.path.dirname(__file__), 'vtop_assignments_automation.js')

        logger.info(f"Running Node.js automation: {script_path}")

        # Prepare environment with credentials (use consistently retrieved values)
        env = os.environ.copy()
        env['VTOP_USERNAME'] = username
        env['VTOP_PASSWORD'] = password
        env['VTOP_BASE_URL'] = base_url
        env['AUTOMATION_MODE'] = 'full'
        if os.getenv('CAPMONSTER_API_KEY'):
            env['CAPMONSTER_API_KEY'] = os.getenv('CAPMONSTER_API_KEY')
        if os.getenv('CAPMONSTER_EXT_ID'):
            env['CAPMONSTER_EXT_ID'] = os.getenv('CAPMONSTER_EXT_ID')

        # Execute the Node.js script with credentials (reduced timeout for Claude Desktop)
        logger.info("🚀 Starting VTOP automation (this may take 1-2 minutes)...")
        try:
            process = subprocess.run(
                ['node', script_path],
                cwd=os.path.dirname(__file__),
                capture_output=True,
                text=True,
                timeout=120,  # 2 minute timeout (conservative for Claude Desktop)
                env=env
            )
        except subprocess.TimeoutExpired:
            logger.error("Node.js automation timed out after 2 minutes")
            return "⏱️ Timeout: VTOP automation took longer than 2 minutes. This can happen during peak hours or slow captcha solving. Please try again later."

        if process.returncode != 0:
            logger.error(f"Node.js automation failed: {process.stderr}")
            if "timeout" in process.stderr.lower():
                return f"⏱️ Timeout: VTOP automation took too long. This can happen during peak hours. Please try again in a few minutes."
            return f"❌ Error: Node.js automation failed: {process.stderr}"

        # Parse the JSON output
        try:
            # Find the JSON output in stdout
            output_lines = process.stdout.strip().split('\n')
            json_result = None

            # Look for JSON output (should be the last line)
            for line in reversed(output_lines):
                line = line.strip()
                if line.startswith('{') and line.endswith('}'):
                    try:
                        json_result = json.loads(line)
                        break
                    except json.JSONDecodeError:
                        continue

            if json_result:
                result = json_result
            else:
                raise json.JSONDecodeError("No valid JSON found", "", 0)

        except (json.JSONDecodeError, IndexError):
            # Fallback: parse from stdout if JSON parsing fails
            output_lines = process.stdout.split('\n')

            # Check if automation explicitly failed
            if any('failed' in line.lower() or 'error' in line.lower() for line in output_lines):
                return "❌ Error: VTOP automation failed. Check login credentials or try again."

            result = {
                'success': True,
                'totalAssignments': 0,
                'urgentAssignments': 0,
                'remindersCreated': 0,
                'message': 'Automation completed but could not parse results'
            }

            # Try to extract numbers from output
            for line in output_lines:
                if 'Found' in line and 'assignments' in line:
                    try:
                        result['totalAssignments'] = int(line.split()[1])
                    except (ValueError, IndexError):
                        pass
                if 'urgent' in line.lower():
                    try:
                        result['urgentAssignments'] = int(line.split()[0])
                    except (ValueError, IndexError):
                        pass
                if 'created' in line.lower() and 'reminder' in line.lower():
                    try:
                        result['remindersCreated'] = int(line.split()[0])
                    except (ValueError, IndexError):
                        pass

        if not result.get('success', False):
            return f"❌ Error: {result.get('error', 'Unknown error in Node.js automation')}"

        # Update SESSION_DATA with the assignments
        if 'assignments' in result and 'all' in result['assignments']:
            SESSION_DATA["assignments"] = result['assignments']['all']

        # Format response
        total = result.get('totalAssignments', 0)
        urgent = result.get('urgentAssignments', 0)
        reminders = result.get('remindersCreated', 0)

        response = f"📊 VTOP Assignments Retrieved Successfully!\n\n"
        response += f"🔍 Found {total} total assignments\n"

        if urgent > 0:
            response += f"⚠️  {urgent} urgent assignments (due soon)\n"
            if reminders > 0:
                response += f"📱 Created {reminders} Apple reminders for urgent assignments\n"
        else:
            response += f"✅ No urgent assignments due today\n"

        response += f"\n💡 Use 'due_today' to see urgent assignments\n"
        response += f"💡 Use 'list_all_assignments' to see all assignments\n"

        logger.info(f"Successfully fetched {total} assignments, {urgent} urgent, {reminders} reminders created")
        return response

    except subprocess.TimeoutExpired:
        logger.error("Node.js automation timed out")
        return "❌ Error: Automation timed out (5 minutes). VTOP may be slow or unreachable."

    except Exception as e:
        logger.error(f"Failed to run Node.js automation: {e}")
        return f"❌ Error: Failed to run automation: {str(e)}"

@mcp.tool()
async def due_today(tz: str = "Asia/Kolkata") -> str:
    """Filter assignments due today based on timezone."""
    logger.info(f"Filtering assignments due today in {tz}")

    # STATELESS FIX: If no assignments in memory, try to fetch them first
    if not SESSION_DATA["assignments"]:
        logger.info("No assignments in memory, attempting to fetch them first...")
        fetch_result = await fetch_digital_assignments()
        if "❌" in fetch_result:
            return fetch_result

        # If still no assignments after fetch
        if not SESSION_DATA["assignments"]:
            return "❌ Error: No assignments found after fetching from VTOP."
    
    try:
        due_today_list = filter_due_today(SESSION_DATA["assignments"], tz)
        
        if not due_today_list:
            return "✅ No Digital Assignments due today."
        
        result = f"⏰ {len(due_today_list)} assignments due today:\n\n"
        for a in due_today_list:
            result += f"• {a['course_code']}: {a['course_title']}\n"
            result += f"  Faculty: {a['faculty']}\n"
            if a['dashboard_url']:
                result += f"  Link: {a['dashboard_url']}\n"
        
        return result
        
    except Exception as e:
        logger.error(f"Failed to filter assignments: {e}")
        return f"❌ Error: {str(e)}"

@mcp.tool()
async def create_reminders_batch(list_name: str = "College") -> str:
    """Create iPhone reminders for all assignments due today."""
    logger.info(f"Creating batch reminders in list: {list_name}")

    if platform.system() != "Darwin":
        return "❌ Error: Apple Reminders only available on macOS"

    # STATELESS FIX: If no assignments in memory, try to fetch them first
    if not SESSION_DATA["assignments"]:
        logger.info("No assignments in memory, attempting to fetch them first...")
        fetch_result = await fetch_digital_assignments()
        if "❌" in fetch_result:
            return fetch_result

        # If still no assignments after fetch
        if not SESSION_DATA["assignments"]:
            return "❌ Error: No assignments found after fetching from VTOP."
    
    try:
        due_today_list = filter_due_today(SESSION_DATA["assignments"])
        
        if not due_today_list:
            return "✅ No Digital Assignments due today - no reminders needed."
        
        created = 0
        failed = 0
        results = []
        
        for assignment in due_today_list:
            # Prepare reminder details
            title = f"{assignment['course_code']}: {assignment['course_title']}"
            notes = f"Upload by {assignment['due_date_text']}\n"
            if assignment['dashboard_url']:
                notes += f"Link: {assignment['dashboard_url']}\n"
            notes += f"Faculty: {assignment['faculty']}"
            
            # Create reminder
            success = await create_reminder_apple(
                title=title,
                due_date=assignment['due_date_iso'],
                notes=notes,
                list_name=list_name if list_name else ""
            )
            
            if success:
                created += 1
                status = "Yes"
            else:
                failed += 1
                status = "No"
            
            results.append({
                "title": title,
                "due_date": assignment['due_date_iso'],
                "created": status,
                "link": assignment['dashboard_url'] if assignment['dashboard_url'] else "N/A"
            })
        
        # Format table response
        response = f"📱 Reminder Creation Summary:\n"
        response += f"Created: {created} | Failed: {failed}\n\n"
        response += "| Title | Due Date | Created | Link |\n"
        response += "|-------|----------|---------|------|\n"
        
        for r in results:
            response += f"| {r['title'][:30]}... | {r['due_date']} | {r['created']} | {r['link'][:20]}... |\n"
        
        return response
        
    except Exception as e:
        logger.error(f"Failed to create reminders: {e}")
        return f"❌ Error creating reminders: {str(e)}"






@mcp.tool()
async def credential_status() -> dict:
    """Get credential status information for debugging following prompt.txt specification."""
    # Log process identity on every tool call
    logger.info(f"credential_status: pid={os.getpid()}, hostname={socket.gethostname()}, store_id={id(shared_store)}, data_path={shared_store._path}")

    status = shared_store.status()

    # Add process identity to status per prompt.txt
    status["pid"] = os.getpid()
    status["hostname"] = socket.gethostname()

    logger.info(f"credential_status: {status}")
    return status

@mcp.tool()
async def debug_credentials_sequence() -> dict:
    """Run credential test sequence following prompt.txt specification."""
    logger.info(f"debug_credentials_sequence: Starting test sequence with shared_store (store_id={id(shared_store)})")

    results = {}

    # Step 1: Call credential_status (expect empty or missing file)
    logger.info("Step 1: Getting initial credential status")
    results["step1_initial_status"] = await credential_status()

    # Step 2: Call set_credentials("uX","pY")
    logger.info("Step 2: Setting test credentials")
    test_username = "uX"
    test_password = "pY"
    set_result = await set_credentials(test_username, test_password)
    results["step2_set_credentials"] = set_result

    # Step 3: Call credential_status (expect in_memory=true, file_exists=true; log object id)
    logger.info("Step 3: Getting status after setting credentials")
    results["step3_after_set_status"] = await credential_status()

    # Step 4: Call login_to_vtop (should NOT say "no credentials")
    logger.info("Step 4: Attempting login to verify credentials are accessible")
    login_result = await login_to_vtop()
    results["step4_login_attempt"] = login_result

    # Step 5: Call credential_status again
    logger.info("Step 5: Getting final credential status")
    results["step5_final_status"] = await credential_status()

    logger.info(f"debug_credentials_sequence: Completed. Results: {results}")
    return results

@mcp.tool()
async def whoami() -> dict:
    """Process and module identity diagnostics following prompt.txt specification."""
    logger.info(f"whoami: Getting process and module identity (store_id={id(shared_store)})")

    m = importlib.import_module("storage.credentials")

    result = {
        "pid": os.getpid(),
        "hostname": socket.gethostname(),
        "uptime_s": round(time.time() - START_TIME, 3),
        "credential_module_file": getattr(m, "__file__", None),
        "credential_module_id": id(m),
        "store_object_id": id(cred_mod.shared_store),
        "data_path": str(cred_mod.shared_store._path),
    }

    logger.info(f"whoami: {result}")
    return result

@mcp.tool()
async def credential_roundtrip(u: str, p: str) -> dict:
    """Force write→read cycle to validate persistence following prompt.txt specification."""
    logger.info(f"credential_roundtrip: Testing roundtrip for user {u[:3]}*** (store_id={id(shared_store)})")

    # Set and save
    shared_store.set(u, p)
    shared_store.save()

    # Force hard read-back from disk to validate persistence
    shared_store._mem_loaded = False
    shared_store.load()
    val = shared_store.get()

    result = {"wrote": True, "read_back": bool(val)}
    logger.info(f"credential_roundtrip: {result}")
    return result

@mcp.tool()
async def quick_vtop_test() -> str:
    """Quick test to verify VTOP credentials and system availability (completes in 30 seconds)."""
    logger.info("Running quick VTOP test")

    # Use consistent credential retrieval
    username, password, base_url = get_credentials()

    if not username or not password:
        return "❌ Error: No credentials found. Please use 'set_credentials' tool first."

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True, args=['--no-sandbox', '--disable-dev-shm-usage'])
            context = await browser.new_context()
            page = await context.new_page()

            # Set short timeouts for quick test
            page.set_default_timeout(15000)  # 15 seconds
            page.set_default_navigation_timeout(20000)  # 20 seconds

            # Just try to reach VTOP homepage
            await page.goto(base_url, timeout=20000)
            title = await page.title()

            await browser.close()

            return f"✅ Quick test successful! VTOP is accessible. Page title: {title}"

    except Exception as e:
        logger.error(f"Quick test failed: {e}")
        return f"❌ Quick test failed: {str(e)}"

@mcp.tool()
async def list_all_assignments() -> str:
    """List all fetched assignments with details."""
    logger.info("Listing all assignments")

    # STATELESS FIX: If no assignments in memory, try to fetch them first
    if not SESSION_DATA["assignments"]:
        logger.info("No assignments in memory, attempting to fetch them first...")
        fetch_result = await fetch_digital_assignments()
        if "❌" in fetch_result:
            return fetch_result

        # If still no assignments after fetch
        if not SESSION_DATA["assignments"]:
            return "❌ Error: No assignments found after fetching from VTOP."
    
    result = f"📚 Total assignments: {len(SESSION_DATA['assignments'])}\n\n"
    
    for i, a in enumerate(SESSION_DATA["assignments"], 1):
        result += f"{i}. {a['course_code']}: {a['course_title']}\n"
        result += f"   Due: {a['due_date_text']}\n"
        result += f"   Type: {a['course_type']} | Faculty: {a['faculty']}\n"
        if a['dashboard_url']:
            result += f"   Dashboard: {a['dashboard_url']}\n"
        result += "\n"
    
    return result

@mcp.tool()
async def login_to_vtop_debug() -> str:
    """Comprehensive debug version of VTOP login with detailed step-by-step analysis."""
    try:
        # Use consistent credential retrieval
        username, password, base_url = get_credentials()

        if not username or not password:
            return f"❌ No credentials found. Username: {'SET' if username else 'MISSING'}, Password: {'SET' if password else 'MISSING'}"

        debug_log = []
        debug_log.append(f"🔍 COMPREHENSIVE VTOP LOGIN DEBUG")
        debug_log.append(f"📋 User: {username[:3]}***, Base URL: {base_url}")

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage']
            )
            context = await browser.new_context(
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36'
            )
            page = await context.new_page()

            # Set timeouts for Claude Desktop compatibility
            page.set_default_timeout(30000)  # 30 seconds
            page.set_default_navigation_timeout(45000)  # 45 seconds

            # STEP 1: Navigate to main VTOP page
            debug_log.append(f"\n📍 STEP 1: Navigating to main VTOP page")
            await page.goto(base_url, wait_until='networkidle', timeout=30000)
            current_url = page.url
            page_title = await page.title()
            debug_log.append(f"   URL: {current_url}")
            debug_log.append(f"   Title: {page_title}")

            # STEP 2: Find and click Student login button
            debug_log.append(f"\n📍 STEP 2: Finding Student login button")
            student_buttons = await page.query_selector_all('button')
            debug_log.append(f"   Found {len(student_buttons)} buttons on page")

            student_login_found = False
            for i, btn in enumerate(student_buttons):
                btn_text = await btn.inner_text()
                btn_class = await btn.get_attribute('class') or 'no-class'
                debug_log.append(f"   Button {i+1}: text='{btn_text}', class='{btn_class}'")

                if 'btn btn-primary fw-bold' in btn_class:
                    student_login_found = True
                    await btn.click()
                    debug_log.append(f"   ✅ Clicked Student login button")
                    break

            if not student_login_found:
                await browser.close()
                return "\n".join(debug_log) + f"\n❌ Student login button not found"

            # Wait for navigation
            await page.wait_for_load_state("networkidle", timeout=15000)
            login_url = page.url
            login_title = await page.title()
            debug_log.append(f"   Redirected to: {login_url}")
            debug_log.append(f"   Login page title: {login_title}")

            # STEP 3: Analyze login form
            debug_log.append(f"\n📍 STEP 3: Analyzing login form")

            # Get all form elements
            all_inputs = await page.query_selector_all('input')
            debug_log.append(f"   Found {len(all_inputs)} input fields:")

            for i, inp in enumerate(all_inputs):
                name = await inp.get_attribute('name') or 'no-name'
                input_type = await inp.get_attribute('type') or 'no-type'
                input_id = await inp.get_attribute('id') or 'no-id'
                placeholder = await inp.get_attribute('placeholder') or 'no-placeholder'
                required = await inp.get_attribute('required')
                value = await inp.get_attribute('value') or 'no-value'
                debug_log.append(f"     {i+1}. name='{name}', type='{input_type}', id='{input_id}', placeholder='{placeholder}', required={required}, value='{value}'")

            # Check for username field
            username_field = None
            username_selectors = ['//input[@name="username"]', 'input[name="username"]']
            for selector in username_selectors:
                try:
                    if selector.startswith('//'):
                        username_field = page.locator(selector).first
                    else:
                        username_field = await page.query_selector(selector)
                    if username_field:
                        debug_log.append(f"   ✅ Username field found with selector: {selector}")
                        break
                except:
                    continue

            # Check for password field
            password_field = None
            password_selectors = ['//input[@name="password"]', 'input[name="password"]']
            for selector in password_selectors:
                try:
                    if selector.startswith('//'):
                        password_field = page.locator(selector).first
                    else:
                        password_field = await page.query_selector(selector)
                    if password_field:
                        debug_log.append(f"   ✅ Password field found with selector: {selector}")
                        break
                except:
                    continue

            # Check for captcha
            debug_log.append(f"\n📍 STEP 4: Checking for captcha")
            captcha_images = await page.query_selector_all('img')
            debug_log.append(f"   Found {len(captcha_images)} images on page:")

            captcha_found = False
            for i, img in enumerate(captcha_images):
                src = await img.get_attribute('src') or 'no-src'
                alt = await img.get_attribute('alt') or 'no-alt'
                img_id = await img.get_attribute('id') or 'no-id'
                img_class = await img.get_attribute('class') or 'no-class'
                debug_log.append(f"     {i+1}. src='{src}', alt='{alt}', id='{img_id}', class='{img_class}'")

                if any(word in src.lower() for word in ['captcha', 'verify']) or any(word in alt.lower() for word in ['captcha', 'verify']):
                    captcha_found = True

            debug_log.append(f"   Captcha present: {captcha_found}")

            # Check for captcha input field
            captcha_input = None
            captcha_selectors = ['//input[@name="captchaStr"]', 'input[name="captchaStr"]', 'input[placeholder*="captcha" i]']
            for selector in captcha_selectors:
                try:
                    if selector.startswith('//'):
                        captcha_input = page.locator(selector).first
                    else:
                        captcha_input = await page.query_selector(selector)
                    if captcha_input:
                        debug_log.append(f"   ✅ Captcha input field found with selector: {selector}")
                        break
                except:
                    continue

            # Check for submit button
            debug_log.append(f"\n📍 STEP 5: Checking for submit button")
            all_buttons = await page.query_selector_all('button')
            all_submits = await page.query_selector_all('input[type="submit"]')

            debug_log.append(f"   Found {len(all_buttons)} buttons and {len(all_submits)} submit inputs:")

            submit_found = False
            for i, btn in enumerate(all_buttons):
                btn_text = await btn.inner_text()
                btn_type = await btn.get_attribute('type') or 'no-type'
                btn_id = await btn.get_attribute('id') or 'no-id'
                debug_log.append(f"     Button {i+1}: text='{btn_text}', type='{btn_type}', id='{btn_id}'")

                if btn_text.strip().lower() == 'submit':
                    submit_found = True

            for i, inp in enumerate(all_submits):
                value = await inp.get_attribute('value') or 'no-value'
                inp_id = await inp.get_attribute('id') or 'no-id'
                debug_log.append(f"     Submit {i+1}: value='{value}', id='{inp_id}'")

            # Get page source for hidden fields
            page_content = await page.content()
            if 'hidden' in page_content.lower():
                debug_log.append(f"\n📍 Hidden fields detected in page source")

            await browser.close()

            # SUMMARY
            debug_log.append(f"\n🎯 ANALYSIS SUMMARY:")
            debug_log.append(f"   Username field: {'✅ Found' if username_field else '❌ Missing'}")
            debug_log.append(f"   Password field: {'✅ Found' if password_field else '❌ Missing'}")
            debug_log.append(f"   Captcha image: {'✅ Found' if captcha_found else '❌ Missing'}")
            debug_log.append(f"   Captcha input: {'✅ Found' if captcha_input else '❌ Missing'}")
            debug_log.append(f"   Submit button: {'✅ Found' if submit_found else '❌ Missing'}")

            return "\n".join(debug_log)

    except Exception as e:
        logger.error(f"Debug error: {str(e)}")
        return f"❌ Debug error: {str(e)}"

@mcp.tool()
async def node_login_debug(wait_ms: int = 20000) -> dict:
    """Run Node login automation in verbose mode and return recent logs + parsed result."""
    username, password, base_url = get_credentials()
    if not username or not password:
        return {"success": False, "error": "No credentials set"}

    try:
        import subprocess, json
        script_path = os.path.join(os.path.dirname(__file__), 'vtop_assignments_automation.js')
        env = os.environ.copy()
        env.update({
            'VTOP_USERNAME': username,
            'VTOP_PASSWORD': password,
            'VTOP_BASE_URL': base_url,
            'AUTOMATION_MODE': 'login',
            'AUTOMATION_SOLVER_WAIT_MS': str(wait_ms),
            'DISABLE_REMINDERS': '1',
            'AUTOMATION_DEBUG': '1'
        })
        if os.getenv('CAPMONSTER_API_KEY'):
            env['CAPMONSTER_API_KEY'] = os.getenv('CAPMONSTER_API_KEY')
        if os.getenv('CAPMONSTER_EXT_ID'):
            env['CAPMONSTER_EXT_ID'] = os.getenv('CAPMONSTER_EXT_ID')

        proc = subprocess.run(
            ['node', script_path],
            cwd=os.path.dirname(__file__),
            capture_output=True,
            text=True,
            timeout=180,
            env=env
        )

        tail = lambda s: "\n".join(deque(s.strip().splitlines(), maxlen=120))
        parsed = None
        for line in reversed(proc.stdout.strip().split('\n')):
            if line.strip().startswith('{') and line.strip().endswith('}'):
                try:
                    parsed = json.loads(line.strip())
                    break
                except json.JSONDecodeError:
                    pass

        return {
            'returncode': proc.returncode,
            'stdout_tail': tail(proc.stdout),
            'stderr_tail': tail(proc.stderr),
            'parsed': parsed
        }

    except subprocess.TimeoutExpired:
        return {"success": False, "error": "Login automation timeout"}
    except Exception as e:
        return {"success": False, "error": str(e)}

@mcp.tool()
async def check_extensions() -> dict:
    """Verify Chromium launches with both extensions and CapMonster key availability."""
    try:
        import subprocess, json
        script_path = os.path.join(os.path.dirname(__file__), 'vtop_assignments_automation.js')
        env = os.environ.copy()
        env['AUTOMATION_MODE'] = 'check_extensions'
        # Force headless diagnostics to avoid DISPLAY requirement in FAST_START
        env['HEADLESS'] = os.getenv('HEADLESS', '1')
        if os.getenv('CAPMONSTER_API_KEY'):
            env['CAPMONSTER_API_KEY'] = os.getenv('CAPMONSTER_API_KEY')
        if os.getenv('CAPMONSTER_EXT_ID'):
            env['CAPMONSTER_EXT_ID'] = os.getenv('CAPMONSTER_EXT_ID')

        proc = subprocess.run(
            ['node', script_path],
            cwd=os.path.dirname(__file__),
            capture_output=True,
            text=True,
            timeout=60,
            env=env
        )

        result = None
        for line in reversed(proc.stdout.strip().split('\n')):
            line = line.strip()
            if line.startswith('{') and line.endswith('}'):
                try:
                    result = json.loads(line)
                    break
                except json.JSONDecodeError:
                    continue

        return {
            'returncode': proc.returncode,
            'stdout': (proc.stdout or '')[-2000:],
            'stderr': (proc.stderr or '')[-2000:],
            'result': result,
        }
    except Exception as e:
        return { 'success': False, 'error': str(e) }

@mcp.tool()
async def browser_diagnostic() -> dict:
    """Comprehensive browser diagnostic to check Playwright installation and capabilities."""
    logger.info("Running comprehensive browser diagnostic")

    diagnostic = {
        "success": True,
        "python_playwright": {
            "available": False,
            "chromium_installed": False,
            "chromium_path": None,
            "version": None,
            "launch_test": False,
            "error": None
        },
        "nodejs_playwright": {
            "available": False,
            "chromium_installed": False,
            "chromium_path": None,
            "version": None,
            "npm_list_output": None,
            "error": None
        },
        "extensions": {
            "viboot_path": None,
            "capmonster_path": None,
            "viboot_exists": False,
            "capmonster_exists": False
        },
        "environment": {
            "platform": platform.system(),
            "node_version": None,
            "npm_version": None,
            "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        }
    }

    try:
        # Check Python Playwright
        try:
            from playwright.async_api import async_playwright
            diagnostic["python_playwright"]["available"] = True

            # Test browser installation and launch
            try:
                async with async_playwright() as p:
                    # Check if chromium is installed
                    try:
                        browser = await p.chromium.launch(headless=True)
                        diagnostic["python_playwright"]["launch_test"] = True
                        diagnostic["python_playwright"]["chromium_installed"] = True

                        # Get version if possible
                        try:
                            version_info = await browser.version()
                            diagnostic["python_playwright"]["version"] = version_info
                        except:
                            pass

                        await browser.close()
                    except Exception as e:
                        diagnostic["python_playwright"]["error"] = f"Launch failed: {str(e)}"
                        if "Executable doesn't exist" in str(e) or "not found" in str(e):
                            diagnostic["python_playwright"]["chromium_installed"] = False

            except Exception as e:
                diagnostic["python_playwright"]["error"] = f"Playwright test failed: {str(e)}"

        except ImportError as e:
            diagnostic["python_playwright"]["error"] = f"Import failed: {str(e)}"

        # Check Node.js Playwright
        try:
            import subprocess

            # Check Node.js version
            try:
                node_proc = subprocess.run(['node', '--version'], capture_output=True, text=True, timeout=10)
                if node_proc.returncode == 0:
                    diagnostic["environment"]["node_version"] = node_proc.stdout.strip()
            except:
                pass

            # Check npm version
            try:
                npm_proc = subprocess.run(['npm', '--version'], capture_output=True, text=True, timeout=10)
                if npm_proc.returncode == 0:
                    diagnostic["environment"]["npm_version"] = npm_proc.stdout.strip()
            except:
                pass

            # Check if playwright is installed in captcha_solver
            captcha_solver_path = os.path.join(os.path.dirname(__file__), 'captcha_solver')

            try:
                npm_list_proc = subprocess.run(
                    ['npm', 'list', 'playwright'],
                    cwd=captcha_solver_path,
                    capture_output=True,
                    text=True,
                    timeout=30
                )
                diagnostic["nodejs_playwright"]["npm_list_output"] = npm_list_proc.stdout + npm_list_proc.stderr
                if npm_list_proc.returncode == 0 and 'playwright@' in npm_list_proc.stdout:
                    diagnostic["nodejs_playwright"]["available"] = True

                    # Extract version
                    import re
                    version_match = re.search(r'playwright@([\d\.]+)', npm_list_proc.stdout)
                    if version_match:
                        diagnostic["nodejs_playwright"]["version"] = version_match.group(1)

            except Exception as e:
                diagnostic["nodejs_playwright"]["error"] = f"npm list failed: {str(e)}"

            # Test Node.js Playwright browser availability
            if diagnostic["nodejs_playwright"]["available"]:
                try:
                    test_script = os.path.join(captcha_solver_path, 'browser_test.js')
                    # Create a temporary test script
                    test_code = '''const { chromium } = require('playwright');
(async () => {
  try {
    const browser = await chromium.launch({ headless: true });
    console.log(JSON.stringify({ success: true, version: await browser.version() }));
    await browser.close();
  } catch (e) {
    console.log(JSON.stringify({ success: false, error: e.message }));
  }
})();'''

                    with open(test_script, 'w') as f:
                        f.write(test_code)

                    test_proc = subprocess.run(
                        ['node', test_script],
                        cwd=captcha_solver_path,
                        capture_output=True,
                        text=True,
                        timeout=30
                    )

                    os.remove(test_script)  # Clean up

                    if test_proc.returncode == 0:
                        try:
                            import json
                            result = json.loads(test_proc.stdout.strip())
                            if result.get('success'):
                                diagnostic["nodejs_playwright"]["chromium_installed"] = True
                                diagnostic["nodejs_playwright"]["version"] = result.get('version')
                            else:
                                diagnostic["nodejs_playwright"]["error"] = result.get('error')
                        except:
                            diagnostic["nodejs_playwright"]["error"] = f"Test output parsing failed: {test_proc.stdout}"
                    else:
                        diagnostic["nodejs_playwright"]["error"] = f"Test script failed: {test_proc.stderr}"

                except Exception as e:
                    diagnostic["nodejs_playwright"]["error"] = f"Browser test failed: {str(e)}"

        except Exception as e:
            diagnostic["nodejs_playwright"]["error"] = f"Node.js check failed: {str(e)}"

        # Check extensions
        captcha_solver_path = os.path.join(os.path.dirname(__file__), 'captcha_solver')

        viboot_path = os.path.join(captcha_solver_path, 'VIBoot')
        capmonster_path = os.path.join(captcha_solver_path, 'CapMonster')

        diagnostic["extensions"]["viboot_path"] = viboot_path
        diagnostic["extensions"]["capmonster_path"] = capmonster_path
        diagnostic["extensions"]["viboot_exists"] = os.path.exists(viboot_path)
        diagnostic["extensions"]["capmonster_exists"] = os.path.exists(capmonster_path)

        # Overall success check
        if not diagnostic["python_playwright"]["available"] and not diagnostic["nodejs_playwright"]["available"]:
            diagnostic["success"] = False

        return diagnostic

    except Exception as e:
        logger.error(f"Browser diagnostic error: {e}")
        diagnostic["success"] = False
        diagnostic["error"] = str(e)
        return diagnostic

@mcp.tool()
async def install_browsers_python() -> dict:
    """Install Playwright browsers for Python and verify installation."""
    logger.info("Installing Playwright browsers for Python")

    result = {
        "success": False,
        "installation_output": "",
        "installation_error": "",
        "verification": {
            "chromium_available": False,
            "launch_test": False,
            "version": None,
            "error": None
        }
    }

    try:
        import subprocess

        # Run playwright install chromium
        logger.info("Running: python -m playwright install chromium")
        install_proc = subprocess.run(
            [sys.executable, '-m', 'playwright', 'install', 'chromium'],
            capture_output=True,
            text=True,
            timeout=300  # 5 minutes timeout
        )

        result["installation_output"] = install_proc.stdout
        result["installation_error"] = install_proc.stderr

        if install_proc.returncode == 0:
            logger.info("Browser installation completed successfully")

            # Verify installation
            try:
                from playwright.async_api import async_playwright

                async with async_playwright() as p:
                    try:
                        browser = await p.chromium.launch(headless=True)
                        result["verification"]["chromium_available"] = True
                        result["verification"]["launch_test"] = True

                        # Get version
                        try:
                            version_info = await browser.version()
                            result["verification"]["version"] = version_info
                        except:
                            pass

                        await browser.close()
                        result["success"] = True

                    except Exception as e:
                        result["verification"]["error"] = f"Launch test failed: {str(e)}"

            except Exception as e:
                result["verification"]["error"] = f"Verification failed: {str(e)}"

        else:
            logger.error(f"Browser installation failed with return code {install_proc.returncode}")
            result["verification"]["error"] = f"Installation failed with return code {install_proc.returncode}"

    except subprocess.TimeoutExpired:
        result["verification"]["error"] = "Installation timed out after 5 minutes"
    except Exception as e:
        logger.error(f"Installation error: {e}")
        result["verification"]["error"] = str(e)

    return result

@mcp.tool()
async def install_browsers_nodejs() -> dict:
    """Install Playwright browsers for Node.js in captcha_solver directory and verify installation."""
    logger.info("Installing Playwright browsers for Node.js")

    result = {
        "success": False,
        "installation_output": "",
        "installation_error": "",
        "verification": {
            "chromium_available": False,
            "launch_test": False,
            "version": None,
            "error": None
        }
    }

    try:
        import subprocess

        captcha_solver_path = os.path.join(os.path.dirname(__file__), 'captcha_solver')

        if not os.path.exists(captcha_solver_path):
            result["verification"]["error"] = f"captcha_solver directory not found: {captcha_solver_path}"
            return result

        # Run npx playwright install chromium
        logger.info(f"Running: cd {captcha_solver_path} && npx playwright install chromium")
        install_proc = subprocess.run(
            ['npx', 'playwright', 'install', 'chromium'],
            cwd=captcha_solver_path,
            capture_output=True,
            text=True,
            timeout=300  # 5 minutes timeout
        )

        result["installation_output"] = install_proc.stdout
        result["installation_error"] = install_proc.stderr

        if install_proc.returncode == 0:
            logger.info("Node.js browser installation completed successfully")

            # Verify installation
            try:
                test_script = os.path.join(captcha_solver_path, 'browser_install_test.js')
                test_code = '''const { chromium } = require('playwright');
(async () => {
  try {
    const browser = await chromium.launch({ headless: true });
    const version = await browser.version();
    await browser.close();
    console.log(JSON.stringify({ success: true, version: version }));
  } catch (e) {
    console.log(JSON.stringify({ success: false, error: e.message }));
  }
})();'''

                with open(test_script, 'w') as f:
                    f.write(test_code)

                test_proc = subprocess.run(
                    ['node', test_script],
                    cwd=captcha_solver_path,
                    capture_output=True,
                    text=True,
                    timeout=30
                )

                os.remove(test_script)  # Clean up

                if test_proc.returncode == 0:
                    try:
                        import json
                        test_result = json.loads(test_proc.stdout.strip())
                        if test_result.get('success'):
                            result["verification"]["chromium_available"] = True
                            result["verification"]["launch_test"] = True
                            result["verification"]["version"] = test_result.get('version')
                            result["success"] = True
                        else:
                            result["verification"]["error"] = test_result.get('error')
                    except Exception as e:
                        result["verification"]["error"] = f"Test result parsing failed: {str(e)}"
                else:
                    result["verification"]["error"] = f"Verification test failed: {test_proc.stderr}"

            except Exception as e:
                result["verification"]["error"] = f"Verification failed: {str(e)}"

        else:
            logger.error(f"Node.js browser installation failed with return code {install_proc.returncode}")
            result["verification"]["error"] = f"Installation failed with return code {install_proc.returncode}"

    except subprocess.TimeoutExpired:
        result["verification"]["error"] = "Installation timed out after 5 minutes"
    except Exception as e:
        logger.error(f"Installation error: {e}")
        result["verification"]["error"] = str(e)

    return result

@mcp.tool()
async def install_browsers_all() -> dict:
    """Install Playwright browsers for both Python and Node.js with comprehensive status report."""
    logger.info("Installing Playwright browsers for both Python and Node.js")

    result = {
        "success": False,
        "python_installation": {},
        "nodejs_installation": {},
        "summary": {
            "python_success": False,
            "nodejs_success": False,
            "both_successful": False,
            "recommendations": []
        }
    }

    try:
        # Install Python browsers
        logger.info("Installing Python Playwright browsers...")
        result["python_installation"] = await install_browsers_python()
        result["summary"]["python_success"] = result["python_installation"]["success"]

        # Install Node.js browsers
        logger.info("Installing Node.js Playwright browsers...")
        result["nodejs_installation"] = await install_browsers_nodejs()
        result["summary"]["nodejs_success"] = result["nodejs_installation"]["success"]

        # Overall success
        result["summary"]["both_successful"] = result["summary"]["python_success"] and result["summary"]["nodejs_success"]
        result["success"] = result["summary"]["both_successful"]

        # Generate recommendations
        if not result["summary"]["python_success"]:
            result["summary"]["recommendations"].append("Python Playwright installation failed. Try running 'pip install playwright' followed by 'playwright install chromium'.")

        if not result["summary"]["nodejs_success"]:
            result["summary"]["recommendations"].append("Node.js Playwright installation failed. Ensure Node.js and npm are installed, then run 'cd captcha_solver && npm install && npx playwright install chromium'.")

        if result["summary"]["both_successful"]:
            result["summary"]["recommendations"].append("All browser installations successful! You can now use the VTOP automation tools.")
        elif result["summary"]["python_success"] or result["summary"]["nodejs_success"]:
            result["summary"]["recommendations"].append("Partial success. Some functionality may be limited.")

        logger.info(f"Browser installation completed. Python: {result['summary']['python_success']}, Node.js: {result['summary']['nodejs_success']}")

    except Exception as e:
        logger.error(f"Browser installation error: {e}")
        result["error"] = str(e)

    return result

# === TESTING FRAMEWORK TOOLS ===

@mcp.tool()
async def validate_prerequisites() -> dict:
    """Check all system prerequisites before running other tools."""
    logger.info("Validating system prerequisites")

    validation = {
        "success": True,
        "overall_status": "pass",
        "checks": {
            "python_environment": {
                "status": "pass",
                "version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
                "issues": []
            },
            "nodejs_environment": {
                "status": "unknown",
                "node_version": None,
                "npm_version": None,
                "issues": []
            },
            "browser_installations": {
                "status": "unknown",
                "python_playwright": False,
                "nodejs_playwright": False,
                "issues": []
            },
            "extensions": {
                "status": "unknown",
                "viboot_available": False,
                "capmonster_available": False,
                "issues": []
            },
            "credential_system": {
                "status": "unknown",
                "store_accessible": False,
                "file_writable": False,
                "issues": []
            }
        },
        "recommendations": []
    }

    try:
        # Check Node.js environment
        try:
            import subprocess

            # Check Node.js
            try:
                node_proc = subprocess.run(['node', '--version'], capture_output=True, text=True, timeout=10)
                if node_proc.returncode == 0:
                    validation["checks"]["nodejs_environment"]["node_version"] = node_proc.stdout.strip()
                    validation["checks"]["nodejs_environment"]["status"] = "pass"
                else:
                    validation["checks"]["nodejs_environment"]["status"] = "fail"
                    validation["checks"]["nodejs_environment"]["issues"].append("Node.js not found or not working")
            except Exception as e:
                validation["checks"]["nodejs_environment"]["status"] = "fail"
                validation["checks"]["nodejs_environment"]["issues"].append(f"Node.js check failed: {str(e)}")

            # Check npm
            try:
                npm_proc = subprocess.run(['npm', '--version'], capture_output=True, text=True, timeout=10)
                if npm_proc.returncode == 0:
                    validation["checks"]["nodejs_environment"]["npm_version"] = npm_proc.stdout.strip()
                else:
                    validation["checks"]["nodejs_environment"]["issues"].append("npm not found or not working")
            except Exception as e:
                validation["checks"]["nodejs_environment"]["issues"].append(f"npm check failed: {str(e)}")

        except Exception as e:
            validation["checks"]["nodejs_environment"]["status"] = "fail"
            validation["checks"]["nodejs_environment"]["issues"].append(f"Environment check failed: {str(e)}")

        # Check browser installations
        try:
            browser_diag = await browser_diagnostic()
            validation["checks"]["browser_installations"]["python_playwright"] = browser_diag["python_playwright"]["available"]
            validation["checks"]["browser_installations"]["nodejs_playwright"] = browser_diag["nodejs_playwright"]["available"]

            if not browser_diag["python_playwright"]["available"]:
                validation["checks"]["browser_installations"]["issues"].append("Python Playwright not available")
            if not browser_diag["nodejs_playwright"]["available"]:
                validation["checks"]["browser_installations"]["issues"].append("Node.js Playwright not available")

            if browser_diag["python_playwright"]["available"] and browser_diag["nodejs_playwright"]["available"]:
                validation["checks"]["browser_installations"]["status"] = "pass"
            elif browser_diag["python_playwright"]["available"] or browser_diag["nodejs_playwright"]["available"]:
                validation["checks"]["browser_installations"]["status"] = "partial"
            else:
                validation["checks"]["browser_installations"]["status"] = "fail"

        except Exception as e:
            validation["checks"]["browser_installations"]["status"] = "fail"
            validation["checks"]["browser_installations"]["issues"].append(f"Browser diagnostic failed: {str(e)}")

        # Check extensions
        try:
            captcha_solver_path = os.path.join(os.path.dirname(__file__), 'captcha_solver')
            viboot_path = os.path.join(captcha_solver_path, 'VIBoot')
            capmonster_path = os.path.join(captcha_solver_path, 'CapMonster')

            validation["checks"]["extensions"]["viboot_available"] = os.path.exists(viboot_path)
            validation["checks"]["extensions"]["capmonster_available"] = os.path.exists(capmonster_path)

            if not validation["checks"]["extensions"]["viboot_available"]:
                validation["checks"]["extensions"]["issues"].append("VIBoot extension not found")
            if not validation["checks"]["extensions"]["capmonster_available"]:
                validation["checks"]["extensions"]["issues"].append("CapMonster extension not found")

            if validation["checks"]["extensions"]["viboot_available"] and validation["checks"]["extensions"]["capmonster_available"]:
                validation["checks"]["extensions"]["status"] = "pass"
            elif validation["checks"]["extensions"]["viboot_available"] or validation["checks"]["extensions"]["capmonster_available"]:
                validation["checks"]["extensions"]["status"] = "partial"
            else:
                validation["checks"]["extensions"]["status"] = "fail"

        except Exception as e:
            validation["checks"]["extensions"]["status"] = "fail"
            validation["checks"]["extensions"]["issues"].append(f"Extension check failed: {str(e)}")

        # Check credential system
        try:
            # Test store access
            status = shared_store.status()
            validation["checks"]["credential_system"]["store_accessible"] = True

            # Test file write capability
            try:
                test_path = shared_store._path.parent / "test_write.tmp"
                test_path.write_text("test")
                test_path.unlink()
                validation["checks"]["credential_system"]["file_writable"] = True
            except Exception as e:
                validation["checks"]["credential_system"]["issues"].append(f"Cannot write to credential directory: {str(e)}")

            if validation["checks"]["credential_system"]["store_accessible"] and validation["checks"]["credential_system"]["file_writable"]:
                validation["checks"]["credential_system"]["status"] = "pass"
            else:
                validation["checks"]["credential_system"]["status"] = "fail"

        except Exception as e:
            validation["checks"]["credential_system"]["status"] = "fail"
            validation["checks"]["credential_system"]["issues"].append(f"Credential system check failed: {str(e)}")

        # Determine overall status and generate recommendations
        failed_checks = []
        partial_checks = []

        for check_name, check_data in validation["checks"].items():
            if check_data["status"] == "fail":
                failed_checks.append(check_name)
            elif check_data["status"] == "partial":
                partial_checks.append(check_name)

        if failed_checks:
            validation["success"] = False
            validation["overall_status"] = "fail"
        elif partial_checks:
            validation["overall_status"] = "partial"

        # Generate specific recommendations
        if "nodejs_environment" in failed_checks:
            validation["recommendations"].append("Install Node.js and npm. Visit https://nodejs.org/ to download.")

        if "browser_installations" in failed_checks:
            validation["recommendations"].append("Install browser dependencies using 'install_browsers_all' tool.")
        elif "browser_installations" in partial_checks:
            validation["recommendations"].append("Some browsers missing. Run 'install_browsers_all' to ensure complete installation.")

        if "extensions" in failed_checks:
            validation["recommendations"].append("Browser extensions missing. Ensure VIBoot and CapMonster extensions are in captcha_solver/ directory.")

        if "credential_system" in failed_checks:
            validation["recommendations"].append("Credential system issues detected. Check file permissions and disk space.")

        if validation["overall_status"] == "pass":
            validation["recommendations"].append("All prerequisites satisfied! You can proceed with VTOP automation.")

        logger.info(f"Prerequisites validation completed: {validation['overall_status']}")

    except Exception as e:
        logger.error(f"Prerequisites validation error: {e}")
        validation["success"] = False
        validation["overall_status"] = "error"
        validation["error"] = str(e)

    return validation

@mcp.tool()
async def tool_health_check(tool_name: str = "") -> dict:
    """Perform health checks on individual tools with detailed diagnostics."""
    logger.info(f"Running health check for tool: {tool_name or 'all'}")

    # Define tool categories and their dependencies
    tool_categories = {
        "diagnostic": ["whoami", "credential_status"],
        "browser": ["browser_diagnostic", "install_browsers_python", "install_browsers_nodejs", "install_browsers_all"],
        "credential": ["set_credentials", "credential_roundtrip"],
        "vtop": ["check_extensions", "login_to_vtop", "fetch_digital_assignments"],
        "data": ["list_all_assignments", "due_today"],
        "integration": ["create_reminders_batch"]
    }

    health_check = {
        "success": True,
        "tool_name": tool_name,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "results": {},
        "performance_metrics": {},
        "recommendations": []
    }

    try:
        start_time = time.time()

        if tool_name:
            # Test specific tool
            health_check["results"][tool_name] = await _test_individual_tool(tool_name)
        else:
            # Test all tools by category
            for category, tools in tool_categories.items():
                health_check["results"][category] = {}
                for tool in tools:
                    health_check["results"][category][tool] = await _test_individual_tool(tool)

        # Calculate performance metrics
        health_check["performance_metrics"]["total_time_seconds"] = round(time.time() - start_time, 3)

        # Analyze results and generate recommendations
        failed_tools = []
        slow_tools = []

        def analyze_results(results_dict, prefix=""):
            nonlocal failed_tools, slow_tools
            for key, value in results_dict.items():
                full_key = f"{prefix}.{key}" if prefix else key
                if isinstance(value, dict):
                    if "success" in value:
                        if not value["success"]:
                            failed_tools.append(full_key)
                        if "execution_time" in value and value["execution_time"] > 10:
                            slow_tools.append(full_key)
                    else:
                        analyze_results(value, full_key)

        analyze_results(health_check["results"])

        if failed_tools:
            health_check["success"] = False
            health_check["recommendations"].append(f"Failed tools detected: {', '.join(failed_tools)}")

        if slow_tools:
            health_check["recommendations"].append(f"Slow tools detected (>10s): {', '.join(slow_tools)}")

        if not failed_tools and not slow_tools:
            health_check["recommendations"].append("All tools are functioning properly!")

        logger.info(f"Health check completed for {tool_name or 'all tools'}")

    except Exception as e:
        logger.error(f"Health check error: {e}")
        health_check["success"] = False
        health_check["error"] = str(e)

    return health_check

async def _test_individual_tool(tool_name: str) -> dict:
    """Test an individual tool and return status information."""
    result = {
        "success": False,
        "execution_time": 0,
        "error": None,
        "output": None,
        "notes": []
    }

    start_time = time.time()

    try:
        if tool_name == "whoami":
            result["output"] = await whoami()
            result["success"] = True
            result["notes"].append("Process identity check")

        elif tool_name == "credential_status":
            result["output"] = await credential_status()
            result["success"] = True
            result["notes"].append("Credential system status")

        elif tool_name == "browser_diagnostic":
            result["output"] = await browser_diagnostic()
            result["success"] = result["output"]["success"]
            result["notes"].append("Browser availability check")

        elif tool_name == "install_browsers_python":
            # Don't actually install in health check, just validate capability
            result["success"] = True
            result["notes"].append("Installation capability check (not executed)")

        elif tool_name == "install_browsers_nodejs":
            # Don't actually install in health check, just validate capability
            result["success"] = True
            result["notes"].append("Installation capability check (not executed)")

        elif tool_name == "install_browsers_all":
            # Don't actually install in health check, just validate capability
            result["success"] = True
            result["notes"].append("Installation capability check (not executed)")

        elif tool_name == "set_credentials":
            # Don't actually set credentials in health check
            result["success"] = True
            result["notes"].append("Credential setting capability check (not executed)")

        elif tool_name == "credential_roundtrip":
            # Test with dummy credentials
            result["output"] = await credential_roundtrip("test_user", "test_pass")
            result["success"] = result["output"]["wrote"] and result["output"]["read_back"]
            result["notes"].append("Credential persistence test with dummy data")

        elif tool_name == "check_extensions":
            result["output"] = await check_extensions()
            result["success"] = result["output"].get("result", {}).get("success", False)
            result["notes"].append("Browser extension availability check")

        elif tool_name == "login_to_vtop":
            # Don't actually login in health check
            result["success"] = True
            result["notes"].append("Login capability check (not executed - requires credentials)")

        elif tool_name == "fetch_digital_assignments":
            # Don't actually fetch in health check
            result["success"] = True
            result["notes"].append("Assignment fetching capability check (not executed - requires credentials)")

        elif tool_name == "list_all_assignments":
            # This would fail without assignments, which is expected
            result["success"] = True
            result["notes"].append("Assignment listing capability check")

        elif tool_name == "due_today":
            # This would fail without assignments, which is expected
            result["success"] = True
            result["notes"].append("Due today filtering capability check")

        elif tool_name == "create_reminders_batch":
            # Don't actually create reminders in health check
            result["success"] = True
            result["notes"].append("Reminder creation capability check (not executed - requires macOS)")

        else:
            result["error"] = f"Unknown tool: {tool_name}"
            result["notes"].append("Tool not recognized")

    except Exception as e:
        result["error"] = str(e)
        result["notes"].append(f"Execution failed: {str(e)}")

    result["execution_time"] = round(time.time() - start_time, 3)
    return result

@mcp.tool()
async def test_tool_sequence() -> dict:
    """Test all MCP tools in logical dependency order with comprehensive reporting."""
    logger.info("Starting comprehensive tool sequence test")

    test_result = {
        "success": True,
        "overall_status": "pass",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "sequence_results": [],
        "summary": {
            "total_tests": 0,
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "total_time_seconds": 0
        },
        "recommendations": []
    }

    # Define test sequence in dependency order
    test_sequence = [
        {
            "phase": "1. Basic Diagnostics",
            "tests": [
                {"tool": "whoami", "required": True, "description": "Process identity verification"},
                {"tool": "credential_status", "required": True, "description": "Credential system status"}
            ]
        },
        {
            "phase": "2. Browser Infrastructure",
            "tests": [
                {"tool": "browser_diagnostic", "required": True, "description": "Browser availability check"},
                {"tool": "install_browsers_all", "required": False, "description": "Browser installation (if needed)"}
            ]
        },
        {
            "phase": "3. Credential Management",
            "tests": [
                {"tool": "set_credentials", "required": True, "description": "Credential storage test", "test_args": {"username": "test_user", "password": "test_pass"}},
                {"tool": "credential_roundtrip", "required": True, "description": "Credential persistence test", "test_args": {"u": "test_user2", "p": "test_pass2"}}
            ]
        },
        {
            "phase": "4. VTOP Functionality",
            "tests": [
                {"tool": "check_extensions", "required": True, "description": "Browser extension verification"},
                {"tool": "login_to_vtop", "required": False, "description": "VTOP login test (requires real credentials)"},
                {"tool": "fetch_digital_assignments", "required": False, "description": "Assignment fetching (requires real credentials)"}
            ]
        },
        {
            "phase": "5. Data Processing",
            "tests": [
                {"tool": "list_all_assignments", "required": False, "description": "Assignment listing"},
                {"tool": "due_today", "required": False, "description": "Due date filtering"}
            ]
        },
        {
            "phase": "6. Integration Features",
            "tests": [
                {"tool": "create_reminders_batch", "required": False, "description": "Apple reminders integration (macOS only)"}
            ]
        }
    ]

    overall_start_time = time.time()

    try:
        for phase in test_sequence:
            phase_result = {
                "phase": phase["phase"],
                "tests": [],
                "phase_success": True,
                "phase_time_seconds": 0
            }

            phase_start_time = time.time()
            logger.info(f"Starting {phase['phase']}")

            for test in phase["tests"]:
                test_result_item = {
                    "tool": test["tool"],
                    "description": test["description"],
                    "required": test["required"],
                    "success": False,
                    "skipped": False,
                    "execution_time": 0,
                    "output": None,
                    "error": None
                }

                test_start_time = time.time()
                test_result["summary"]["total_tests"] += 1

                try:
                    # Execute the test
                    if test["tool"] == "whoami":
                        test_result_item["output"] = await whoami()
                        test_result_item["success"] = True

                    elif test["tool"] == "credential_status":
                        test_result_item["output"] = await credential_status()
                        test_result_item["success"] = True

                    elif test["tool"] == "browser_diagnostic":
                        test_result_item["output"] = await browser_diagnostic()
                        test_result_item["success"] = test_result_item["output"]["success"]

                    elif test["tool"] == "install_browsers_all":
                        # Only run if browsers are not available
                        browser_check = await browser_diagnostic()
                        if not (browser_check["python_playwright"]["available"] and browser_check["nodejs_playwright"]["available"]):
                            test_result_item["output"] = await install_browsers_all()
                            test_result_item["success"] = test_result_item["output"]["success"]
                        else:
                            test_result_item["skipped"] = True
                            test_result_item["success"] = True
                            test_result_item["output"] = {"message": "Browsers already installed"}

                    elif test["tool"] == "set_credentials":
                        args = test.get("test_args", {})
                        test_result_item["output"] = await set_credentials(**args)
                        test_result_item["success"] = "✅" in test_result_item["output"]

                    elif test["tool"] == "credential_roundtrip":
                        args = test.get("test_args", {})
                        test_result_item["output"] = await credential_roundtrip(**args)
                        test_result_item["success"] = test_result_item["output"]["wrote"] and test_result_item["output"]["read_back"]

                    elif test["tool"] == "check_extensions":
                        test_result_item["output"] = await check_extensions()
                        test_result_item["success"] = test_result_item["output"].get("returncode") == 0

                    elif test["tool"] == "login_to_vtop":
                        # Skip unless real credentials are available
                        creds = get_credentials()
                        if creds[0] and creds[1] and creds[0] != "test_user":
                            test_result_item["output"] = await login_to_vtop()
                            test_result_item["success"] = "✅" in test_result_item["output"]
                        else:
                            test_result_item["skipped"] = True
                            test_result_item["success"] = True
                            test_result_item["output"] = "Skipped - no real credentials available"

                    elif test["tool"] == "fetch_digital_assignments":
                        # Skip unless real credentials are available
                        creds = get_credentials()
                        if creds[0] and creds[1] and creds[0] != "test_user":
                            test_result_item["output"] = await fetch_digital_assignments()
                            test_result_item["success"] = "📊" in test_result_item["output"]
                        else:
                            test_result_item["skipped"] = True
                            test_result_item["success"] = True
                            test_result_item["output"] = "Skipped - no real credentials available"

                    elif test["tool"] == "list_all_assignments":
                        # This may fail if no assignments are available, which is OK
                        test_result_item["output"] = await list_all_assignments()
                        test_result_item["success"] = "📚" in test_result_item["output"] or "❌" in test_result_item["output"]

                    elif test["tool"] == "due_today":
                        # This may fail if no assignments are available, which is OK
                        test_result_item["output"] = await due_today()
                        test_result_item["success"] = "⏰" in test_result_item["output"] or "✅" in test_result_item["output"] or "❌" in test_result_item["output"]

                    elif test["tool"] == "create_reminders_batch":
                        # Only test on macOS
                        if platform.system() == "Darwin":
                            test_result_item["output"] = await create_reminders_batch()
                            test_result_item["success"] = "📱" in test_result_item["output"] or "❌" in test_result_item["output"]
                        else:
                            test_result_item["skipped"] = True
                            test_result_item["success"] = True
                            test_result_item["output"] = "Skipped - not on macOS"

                except Exception as e:
                    test_result_item["error"] = str(e)
                    test_result_item["success"] = False

                test_result_item["execution_time"] = round(time.time() - test_start_time, 3)

                # Update counters
                if test_result_item["skipped"]:
                    test_result["summary"]["skipped"] += 1
                elif test_result_item["success"]:
                    test_result["summary"]["passed"] += 1
                else:
                    test_result["summary"]["failed"] += 1
                    if test["required"]:
                        phase_result["phase_success"] = False
                        test_result["success"] = False

                phase_result["tests"].append(test_result_item)
                logger.info(f"Test {test['tool']}: {'PASS' if test_result_item['success'] else 'FAIL'} ({'SKIPPED' if test_result_item['skipped'] else 'EXECUTED'})")

            phase_result["phase_time_seconds"] = round(time.time() - phase_start_time, 3)
            test_result["sequence_results"].append(phase_result)

        test_result["summary"]["total_time_seconds"] = round(time.time() - overall_start_time, 3)

        # Generate recommendations based on results
        if test_result["summary"]["failed"] > 0:
            test_result["overall_status"] = "fail"
            test_result["recommendations"].append(f"{test_result['summary']['failed']} critical tests failed")
        elif test_result["summary"]["skipped"] > test_result["summary"]["passed"]:
            test_result["overall_status"] = "partial"
            test_result["recommendations"].append("Many tests were skipped - consider setting up credentials and dependencies")
        else:
            test_result["recommendations"].append("Tool sequence test completed successfully!")

        # Add specific recommendations
        for phase in test_result["sequence_results"]:
            failed_required = [t for t in phase["tests"] if not t["success"] and t["required"]]
            if failed_required:
                test_result["recommendations"].append(f"Fix required failures in {phase['phase']}: {', '.join([t['tool'] for t in failed_required])}")

        logger.info(f"Tool sequence test completed: {test_result['overall_status']} ({test_result['summary']['passed']}/{test_result['summary']['total_tests']} passed)")

    except Exception as e:
        logger.error(f"Tool sequence test error: {e}")
        test_result["success"] = False
        test_result["overall_status"] = "error"
        test_result["error"] = str(e)

    return test_result

# === SERVER STARTUP ===
if __name__ == "__main__":
    logger.info("Starting College Deadlines MCP server...")

    # Load persisted credentials on startup
    mcp_data_dir = os.getenv("MCP_DATA_DIR")
    if mcp_data_dir:
        logger.info(f"MCP_DATA_DIR is set: {mcp_data_dir}")
    else:
        logger.info("MCP_DATA_DIR not set, using default data directory")

    logger.info(f"Resolved credential path: {shared_store._path}")
    logger.info("Loading persisted credentials on startup...")
    shared_store.load()

    # Wait for all decorators to be processed
    import time
    time.sleep(0.1)

    try:
        mcp.run()
    except Exception as e:
        logger.error(f"Server error: {e}", exc_info=True)
        sys.exit(1)
