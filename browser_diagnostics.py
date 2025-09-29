#!/usr/bin/env python3
"""
Browser diagnostics script for Docker Playwright issues
"""

import os
import subprocess
import json
from pathlib import Path

def check_environment():
    """Check environment variables and paths"""
    env_info = {
        'PLAYWRIGHT_BROWSERS_PATH': os.getenv('PLAYWRIGHT_BROWSERS_PATH'),
        'MCP_DATA_DIR': os.getenv('MCP_DATA_DIR'),
        'DISPLAY': os.getenv('DISPLAY'),
        'PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD': os.getenv('PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD'),
    }

    # Check if directories exist
    browsers_path = env_info['PLAYWRIGHT_BROWSERS_PATH']
    if browsers_path:
        path_obj = Path(browsers_path)
        env_info['browsers_path_exists'] = path_obj.exists()
        env_info['browsers_path_permissions'] = oct(path_obj.stat().st_mode)[-3:] if path_obj.exists() else None

        if path_obj.exists():
            # List contents
            try:
                contents = list(path_obj.iterdir())
                env_info['browsers_path_contents'] = [str(p) for p in contents]
            except Exception as e:
                env_info['browsers_path_contents_error'] = str(e)

    return env_info

def check_python_playwright():
    """Check Python Playwright installation"""
    try:
        from playwright.sync_api import sync_playwright

        info = {'installed': True}

        # Try to launch browser
        try:
            p = sync_playwright()
            browser = p.chromium.launch()
            info['can_launch'] = True
            browser.close()
            p.stop()
        except Exception as e:
            info['can_launch'] = False
            info['launch_error'] = str(e)

        return info
    except ImportError as e:
        return {'installed': False, 'error': str(e)}

def check_nodejs_playwright():
    """Check Node.js Playwright installation"""
    try:
        # Check if Node.js and npm are available
        node_result = subprocess.run(['node', '--version'], capture_output=True, text=True)
        npm_result = subprocess.run(['npm', '--version'], capture_output=True, text=True)

        info = {
            'node_version': node_result.stdout.strip() if node_result.returncode == 0 else None,
            'npm_version': npm_result.stdout.strip() if npm_result.returncode == 0 else None,
        }

        # Check if Playwright is installed in captcha_solver
        captcha_solver_path = Path(__file__).parent / 'captcha_solver'
        if captcha_solver_path.exists():
            # Try to run a simple Playwright check
            test_script = """
const { chromium } = require('playwright');
(async () => {
    try {
        const browser = await chromium.launch();
        console.log('SUCCESS: Node.js Playwright can launch Chromium');
        await browser.close();
    } catch (error) {
        console.log('ERROR:', error.message);
        process.exit(1);
    }
})();
"""

            result = subprocess.run(
                ['node', '-e', test_script],
                cwd=str(captcha_solver_path),
                capture_output=True,
                text=True,
                env={**os.environ, 'PLAYWRIGHT_BROWSERS_PATH': os.getenv('PLAYWRIGHT_BROWSERS_PATH', '/data/ms-playwright')}
            )

            info['playwright_test'] = {
                'returncode': result.returncode,
                'stdout': result.stdout,
                'stderr': result.stderr,
            }
        else:
            info['captcha_solver_path_exists'] = False

        return info
    except Exception as e:
        return {'error': str(e)}

def find_browser_executables():
    """Find browser executables in the system"""
    browsers_path = os.getenv('PLAYWRIGHT_BROWSERS_PATH', '/data/ms-playwright')

    executables = []
    try:
        browsers_pathobj = Path(browsers_path)
        if browsers_pathobj.exists():
            # Look for chrome executables
            for chrome_exe in browsers_pathobj.rglob('chrome'):
                if chrome_exe.is_file() and os.access(chrome_exe, os.X_OK):
                    executables.append({
                        'path': str(chrome_exe),
                        'size': chrome_exe.stat().st_size,
                        'permissions': oct(chrome_exe.stat().st_mode)[-3:],
                    })

            # Also look for chromium executables
            for chromium_exe in browsers_pathobj.rglob('chromium*'):
                if chromium_exe.is_file() and os.access(chromium_exe, os.X_OK):
                    executables.append({
                        'path': str(chromium_exe),
                        'size': chromium_exe.stat().st_size,
                        'permissions': oct(chromium_exe.stat().st_mode)[-3:],
                    })
    except Exception as e:
        return {'error': str(e)}

    return executables

def main():
    """Run all diagnostics and return comprehensive report"""
    report = {
        'environment': check_environment(),
        'python_playwright': check_python_playwright(),
        'nodejs_playwright': check_nodejs_playwright(),
        'browser_executables': find_browser_executables(),
    }

    print(json.dumps(report, indent=2))
    return report

if __name__ == '__main__':
    main()