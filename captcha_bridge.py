#!/usr/bin/env python3
"""
Python-Node.js Bridge for Captcha Solver Integration
"""
import json
import os
import subprocess
import asyncio
import logging
import sys
from pathlib import Path
from typing import Dict, Optional, Tuple
import tempfile

logger = logging.getLogger("captcha_bridge")

class NodeCaptchaSolver:
    """Bridge class to communicate with Node.js captcha solver"""

    def __init__(self, captcha_solver_dir: str = None):
        """
        Initialize the Node.js captcha solver bridge

        Args:
            captcha_solver_dir: Path to the captcha solver directory
        """
        if captcha_solver_dir is None:
            # Default to captcha_solver directory in the same location as this script
            current_dir = Path(__file__).parent
            self.captcha_solver_dir = current_dir / "captcha_solver"
        else:
            self.captcha_solver_dir = Path(captcha_solver_dir)

        self.api_script = self.captcha_solver_dir / "captcha_api.js"
        self.timeout = 120  # 2 minutes timeout for login operations

        # Verify the captcha solver directory exists
        if not self.captcha_solver_dir.exists():
            raise FileNotFoundError(f"Captcha solver directory not found: {self.captcha_solver_dir}")

    async def login_to_vtop(self, username: str, password: str, base_url: str = "https://vtop.vit.ac.in") -> Tuple[bool, str, Optional[str]]:
        """
        Perform login to VTOP using Node.js captcha solver

        Args:
            username: VTOP username
            password: VTOP password
            base_url: VTOP base URL

        Returns:
            Tuple of (success: bool, message: str, cookies: Optional[str])
        """
        try:
            # Prepare the request data
            request_data = {
                "action": "login",
                "username": username,
                "password": password,
                "base_url": base_url
            }

            logger.info(f"Initiating Node.js captcha solver login for user: {username}")

            # Execute the Node.js captcha solver
            result = await self._execute_node_script(request_data)

            if result.get("success"):
                logger.info("Node.js captcha solver login successful")
                return True, result.get("message", "Login successful"), result.get("cookies")
            else:
                logger.error(f"Node.js captcha solver login failed: {result.get('message', 'Unknown error')}")
                return False, result.get("message", "Login failed"), None

        except Exception as e:
            error_msg = f"Error communicating with Node.js captcha solver: {str(e)}"
            logger.error(error_msg)
            return False, error_msg, None

    async def _execute_node_script(self, request_data: Dict) -> Dict:
        """
        Execute the Node.js captcha API script with the given request data

        Args:
            request_data: Dictionary containing request parameters

        Returns:
            Dictionary containing the response from Node.js script
        """
        try:
            # Check if the API script exists
            if not self.api_script.exists():
                raise FileNotFoundError(f"Node.js API script not found: {self.api_script}")

            # Prepare the command
            cmd = ["node", str(self.api_script)]

            # Convert request data to JSON
            input_data = json.dumps(request_data)
            logger.debug(f"Sending to Node.js: {input_data}")

            # Execute the Node.js script
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.captcha_solver_dir
            )

            # Send input and get output
            stdout, stderr = await asyncio.wait_for(
                process.communicate(input=input_data.encode()),
                timeout=self.timeout
            )

            # Check return code
            if process.returncode != 0:
                error_msg = f"Node.js script failed with return code {process.returncode}"
                if stderr:
                    error_msg += f": {stderr.decode()}"
                raise subprocess.CalledProcessError(process.returncode, cmd, stderr)

            # Parse the response
            if stdout:
                response_text = stdout.decode().strip()
                logger.debug(f"Received from Node.js: {response_text}")

                # Try to parse JSON response
                try:
                    return json.loads(response_text)
                except json.JSONDecodeError as e:
                    # If not JSON, return as plain message
                    return {"success": False, "message": f"Invalid JSON response: {response_text}"}
            else:
                return {"success": False, "message": "No response from Node.js script"}

        except asyncio.TimeoutError:
            error_msg = f"Node.js script timeout after {self.timeout} seconds"
            logger.error(error_msg)
            return {"success": False, "message": error_msg}
        except subprocess.CalledProcessError as e:
            error_msg = f"Node.js script execution failed: {e}"
            if e.stderr:
                error_msg += f" - {e.stderr.decode()}"
            logger.error(error_msg)
            return {"success": False, "message": error_msg}
        except Exception as e:
            error_msg = f"Unexpected error executing Node.js script: {str(e)}"
            logger.error(error_msg)
            return {"success": False, "message": error_msg}

    def check_dependencies(self) -> Tuple[bool, str]:
        """
        Check if Node.js and required dependencies are available

        Returns:
            Tuple of (available: bool, message: str)
        """
        try:
            # Check if Node.js is available
            result = subprocess.run(["node", "--version"], capture_output=True, text=True, timeout=10)
            if result.returncode != 0:
                return False, "Node.js is not available"

            node_version = result.stdout.strip()
            logger.info(f"Node.js version: {node_version}")

            # Check if the captcha solver directory exists
            if not self.captcha_solver_dir.exists():
                return False, f"Captcha solver directory not found: {self.captcha_solver_dir}"

            # Check if package.json exists in captcha solver directory
            package_json = self.captcha_solver_dir / "package.json"
            if not package_json.exists():
                return False, f"package.json not found in captcha solver directory"

            # Check if node_modules exists (dependencies installed)
            node_modules = self.captcha_solver_dir / "node_modules"
            if not node_modules.exists():
                return False, f"Node.js dependencies not installed. Run 'cd {self.captcha_solver_dir} && npm install'"

            return True, f"Node.js captcha solver ready (Node.js {node_version})"

        except subprocess.TimeoutError:
            return False, "Node.js check timeout"
        except Exception as e:
            return False, f"Error checking Node.js dependencies: {str(e)}"

# Global instance for easy access
_captcha_solver_instance = None

def get_captcha_solver() -> NodeCaptchaSolver:
    """Get the global captcha solver instance"""
    global _captcha_solver_instance
    if _captcha_solver_instance is None:
        _captcha_solver_instance = NodeCaptchaSolver()
    return _captcha_solver_instance

async def login_with_captcha_solver(username: str, password: str, base_url: str = "https://vtop.vit.ac.in") -> Tuple[bool, str, Optional[str]]:
    """
    Convenience function to perform login using the Node.js captcha solver

    Args:
        username: VTOP username
        password: VTOP password
        base_url: VTOP base URL

    Returns:
        Tuple of (success: bool, message: str, cookies: Optional[str])
    """
    solver = get_captcha_solver()
    return await solver.login_to_vtop(username, password, base_url)

def check_captcha_solver_availability() -> Tuple[bool, str]:
    """
    Check if the Node.js captcha solver is available and ready

    Returns:
        Tuple of (available: bool, message: str)
    """
    try:
        solver = get_captcha_solver()
        return solver.check_dependencies()
    except Exception as e:
        return False, f"Error initializing captcha solver: {str(e)}"