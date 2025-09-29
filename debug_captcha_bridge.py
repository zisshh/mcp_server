#!/usr/bin/env python3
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
