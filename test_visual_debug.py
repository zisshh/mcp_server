#!/usr/bin/env python3
"""
Visual debugging script for the integrated Node.js captcha solver
This script enables Playwright inspector for visual debugging
"""
import os
import sys
import asyncio
import logging

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from captcha_bridge import login_with_captcha_solver, check_captcha_solver_availability

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("visual_debug")

async def test_captcha_solver_visual():
    """Test the captcha solver with visual debugging enabled"""

    print("🔍 Visual Debug Test for Node.js Captcha Solver Integration")
    print("=" * 60)

    # Step 1: Check availability
    print("\n1. Checking Node.js captcha solver availability...")
    available, status = check_captcha_solver_availability()
    print(f"   Status: {status}")

    if not available:
        print("❌ Captcha solver not available. Please run:")
        print("   cd captcha_solver && npm install")
        return False

    print("✅ Captcha solver is available")

    # Step 2: Get credentials from environment or prompt
    username = os.getenv('VTOP_USERNAME')
    password = os.getenv('VTOP_PASSWORD')
    base_url = os.getenv('VTOP_BASE_URL', 'https://vtop.vit.ac.in')

    if not username or not password:
        print("\n2. Getting VTOP credentials...")
        if not username:
            username = input("Enter VTOP username: ").strip()
        if not password:
            password = input("Enter VTOP password: ").strip()
    else:
        print("✅ Using credentials from environment variables")

    if not username or not password:
        print("❌ Username and password are required")
        return False

    # Step 3: Test the login with visual debugging
    print(f"\n3. Testing login for user: {username}")
    print(f"   Base URL: {base_url}")
    print("   🎭 Starting visual debug session...")
    print("   Note: Browser will open with extensions loaded")
    print("   You can watch the captcha solving process in real-time")

    try:
        success, message, cookies = await login_with_captcha_solver(
            username=username,
            password=password,
            base_url=base_url
        )

        print(f"\n4. Login Results:")
        print(f"   Success: {success}")
        print(f"   Message: {message}")
        if cookies:
            print(f"   Cookies: {cookies[:50]}..." if len(cookies) > 50 else f"   Cookies: {cookies}")
        else:
            print("   Cookies: None")

        return success

    except Exception as e:
        print(f"\n❌ Error during login test: {e}")
        logger.exception("Login test failed")
        return False

def create_debug_captcha_api():
    """Create a debug version of the captcha API with inspector enabled"""
    debug_api_content = '''#!/usr/bin/env node
/**
 * Debug version of Node.js API wrapper with Playwright inspector enabled
 */

require('dotenv').config();
const { VITCaptchaSolver } = require('./captcha-solver');

class DebugCaptchaAPI {
    constructor() {
        this.solver = null;
        this.debugMode = true; // Force debug mode
    }

    async initialize() {
        try {
            this.solver = new VITCaptchaSolver();
            // Enable headed mode and slow motion for debugging
            await this.solver.initialize(true); // headed = true

            console.error('🚀 Debug captcha solver initialized successfully');
            console.error('🎭 Browser opened in headed mode with extensions');

            return true;
        } catch (error) {
            console.error('❌ Failed to initialize debug captcha solver:', error.message);
            return false;
        }
    }

    async performLogin(username, password, baseUrl = 'https://vtop.vit.ac.in') {
        try {
            if (!this.solver) {
                const initialized = await this.initialize();
                if (!initialized) {
                    return {
                        success: false,
                        message: 'Failed to initialize debug captcha solver'
                    };
                }
            }

            console.error(`🔐 Debug login attempt for user: ${username}`);
            console.error('📺 Watch the browser window for visual debugging');

            // Perform login with captcha solving using attemptLogin method
            const loginResult = await this.solver.attemptLogin(username, password);

            if (loginResult && loginResult.success) {
                // Get cookies from the browser context
                const cookies = await this.getCookies();

                console.error(`✅ Debug login successful after ${loginResult.attempts} attempts`);

                return {
                    success: true,
                    message: `Debug login successful after ${loginResult.attempts} attempt(s)`,
                    cookies: cookies,
                    session_data: {
                        logged_in: true,
                        username: username,
                        base_url: baseUrl,
                        attempts: loginResult.attempts
                    }
                };
            } else {
                console.error(`❌ Debug login failed: ${loginResult?.error}`);
                return {
                    success: false,
                    message: loginResult?.error || 'Debug login failed after all attempts'
                };
            }

        } catch (error) {
            console.error('❌ Debug login error:', error);
            return {
                success: false,
                message: `Debug login error: ${error.message}`
            };
        }
    }

    async getCookies() {
        try {
            if (!this.solver || !this.solver.context) {
                return '';
            }

            const cookies = await this.solver.context.cookies();
            const cookieString = cookies
                .map(cookie => `${cookie.name}=${cookie.value}`)
                .join('; ');

            const jsessionCookie = cookies.find(cookie => cookie.name === 'JSESSIONID');
            if (jsessionCookie) {
                return jsessionCookie.value;
            }

            return cookieString;
        } catch (error) {
            console.error('Error getting cookies:', error);
            return '';
        }
    }

    async cleanup() {
        try {
            if (this.solver && this.solver.context) {
                console.error('🧹 Closing debug browser context in 5 seconds...');
                console.error('   You can inspect the final state now');

                // Give time to inspect the final state
                await new Promise(resolve => setTimeout(resolve, 5000));

                await this.solver.context.close();
                console.error('🧹 Debug browser context closed');
            }
        } catch (error) {
            console.error('Error during debug cleanup:', error);
        }
    }

    async processRequest(requestData) {
        try {
            const { action, username, password, base_url } = requestData;

            switch (action) {
                case 'login':
                    if (!username || !password) {
                        return {
                            success: false,
                            message: 'Username and password are required'
                        };
                    }
                    return await this.performLogin(username, password, base_url);

                case 'check':
                    return {
                        success: true,
                        message: 'Debug captcha solver is available',
                        version: '1.0.0-debug'
                    };

                default:
                    return {
                        success: false,
                        message: `Unknown action: ${action}`
                    };
            }
        } catch (error) {
            return {
                success: false,
                message: `Error processing debug request: ${error.message}`
            };
        }
    }
}

async function main() {
    const api = new DebugCaptchaAPI();

    try {
        let inputData = '';

        process.stdin.setEncoding('utf8');

        for await (const chunk of process.stdin) {
            inputData += chunk;
        }

        if (!inputData.trim()) {
            throw new Error('No input data received');
        }

        let requestData;
        try {
            requestData = JSON.parse(inputData.trim());
        } catch (error) {
            throw new Error(`Invalid JSON input: ${error.message}`);
        }

        const response = await api.processRequest(requestData);
        console.log(JSON.stringify(response));

    } catch (error) {
        const errorResponse = {
            success: false,
            message: `Debug API Error: ${error.message}`
        };
        console.log(JSON.stringify(errorResponse));
        process.exit(1);
    } finally {
        await api.cleanup();
    }
}

process.on('SIGINT', async () => {
    console.error('🛑 Received SIGINT, cleaning up debug session...');
    process.exit(0);
});

process.on('SIGTERM', async () => {
    console.error('🛑 Received SIGTERM, cleaning up debug session...');
    process.exit(0);
});

if (require.main === module) {
    main().catch(error => {
        console.error('💥 Unhandled debug error:', error);
        const errorResponse = {
            success: false,
            message: `Unhandled debug error: ${error.message}`
        };
        console.log(JSON.stringify(errorResponse));
        process.exit(1);
    });
}

module.exports = { DebugCaptchaAPI };
'''

    with open('/Users/rits/development/college_deadlines-mcp-server/captcha_solver/debug_captcha_api.js', 'w') as f:
        f.write(debug_api_content)

def create_debug_bridge():
    """Create a debug version of the captcha bridge that uses the debug API"""
    debug_bridge_content = '''#!/usr/bin/env python3
"""
Debug version of Python-Node.js Bridge for visual debugging
"""
import json
import subprocess
import asyncio
import logging
from pathlib import Path
from typing import Dict, Optional, Tuple

logger = logging.getLogger("debug_captcha_bridge")

class DebugNodeCaptchaSolver:
    """Debug bridge class to communicate with Node.js captcha solver visually"""

    def __init__(self, captcha_solver_dir: str = None):
        if captcha_solver_dir is None:
            current_dir = Path(__file__).parent
            self.captcha_solver_dir = current_dir / "captcha_solver"
        else:
            self.captcha_solver_dir = Path(captcha_solver_dir)

        self.debug_api_script = self.captcha_solver_dir / "debug_captcha_api.js"
        self.timeout = 300  # 5 minutes timeout for debug sessions

        if not self.captcha_solver_dir.exists():
            raise FileNotFoundError(f"Captcha solver directory not found: {self.captcha_solver_dir}")

    async def login_to_vtop(self, username: str, password: str, base_url: str = "https://vtop.vit.ac.in") -> Tuple[bool, str, Optional[str]]:
        """Perform login with visual debugging enabled"""
        try:
            request_data = {
                "action": "login",
                "username": username,
                "password": password,
                "base_url": base_url
            }

            logger.info(f"Starting debug login for user: {username}")
            print(f"🎭 Opening browser with visual debugging...")
            print(f"   You'll see the browser automation in real-time")
            print(f"   Extensions will be loaded and captcha solving will be visible")

            result = await self._execute_debug_node_script(request_data)

            if result.get("success"):
                logger.info("Debug login successful")
                return True, result.get("message", "Debug login successful"), result.get("cookies")
            else:
                logger.error(f"Debug login failed: {result.get('message', 'Unknown error')}")
                return False, result.get("message", "Debug login failed"), None

        except Exception as e:
            error_msg = f"Error in debug captcha solver: {str(e)}"
            logger.error(error_msg)
            return False, error_msg, None

    async def _execute_debug_node_script(self, request_data: Dict) -> Dict:
        """Execute the debug Node.js script with visual feedback"""
        try:
            if not self.debug_api_script.exists():
                raise FileNotFoundError(f"Debug API script not found: {self.debug_api_script}")

            cmd = ["node", str(self.debug_api_script)]
            input_data = json.dumps(request_data)

            print(f"🚀 Executing debug command: {' '.join(cmd)}")
            logger.debug(f"Sending to debug Node.js: {input_data}")

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.captcha_solver_dir
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(input=input_data.encode()),
                timeout=self.timeout
            )

            if stderr:
                stderr_text = stderr.decode()
                print(f"🔍 Debug output: {stderr_text}")

            if process.returncode != 0:
                error_msg = f"Debug script failed with return code {process.returncode}"
                if stderr:
                    error_msg += f": {stderr.decode()}"
                raise subprocess.CalledProcessError(process.returncode, cmd, stderr)

            if stdout:
                response_text = stdout.decode().strip()
                logger.debug(f"Received from debug Node.js: {response_text}")

                try:
                    return json.loads(response_text)
                except json.JSONDecodeError as e:
                    return {"success": False, "message": f"Invalid JSON response: {response_text}"}
            else:
                return {"success": False, "message": "No response from debug script"}

        except asyncio.TimeoutError:
            error_msg = f"Debug script timeout after {self.timeout} seconds"
            logger.error(error_msg)
            return {"success": False, "message": error_msg}
        except subprocess.CalledProcessError as e:
            error_msg = f"Debug script execution failed: {e}"
            if e.stderr:
                error_msg += f" - {e.stderr.decode()}"
            logger.error(error_msg)
            return {"success": False, "message": error_msg}
        except Exception as e:
            error_msg = f"Unexpected error in debug script: {str(e)}"
            logger.error(error_msg)
            return {"success": False, "message": error_msg}

# Global debug instance
_debug_captcha_solver_instance = None

def get_debug_captcha_solver() -> DebugNodeCaptchaSolver:
    """Get the debug captcha solver instance"""
    global _debug_captcha_solver_instance
    if _debug_captcha_solver_instance is None:
        _debug_captcha_solver_instance = DebugNodeCaptchaSolver()
    return _debug_captcha_solver_instance

async def debug_login_with_captcha_solver(username: str, password: str, base_url: str = "https://vtop.vit.ac.in") -> Tuple[bool, str, Optional[str]]:
    """Debug login function with visual feedback"""
    solver = get_debug_captcha_solver()
    return await solver.login_to_vtop(username, password, base_url)
'''

    with open('/Users/rits/development/college_deadlines-mcp-server/debug_captcha_bridge.py', 'w') as f:
        f.write(debug_bridge_content)

if __name__ == "__main__":
    # Create debug versions
    print("🔧 Creating debug components...")
    create_debug_captcha_api()
    create_debug_bridge()

    # Run the visual debug test
    asyncio.run(test_captcha_solver_visual())