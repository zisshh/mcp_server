#!/bin/bash

# Enhanced MCP Server Startup Script with Comprehensive Checks
# Maintains MCP protocol stdout while logging diagnostics to stderr

set -euo pipefail

# Startup timing
STARTUP_BEGIN=$(date +%s.%3N)

# Logging functions
log_info() { { echo "[INFO] $(date +%H:%M:%S) $*"; } >&2; }
log_warn() { { echo "[WARN] $(date +%H:%M:%S) $*"; } >&2; }
log_error() { { echo "[ERROR] $(date +%H:%M:%S) $*"; } >&2; }
log_timing() {
  local end_time=$(date +%s.%3N)
  local duration=$(echo "$end_time - $1" | bc -l 2>/dev/null || echo "0")
  { echo "[TIMING] $(date +%H:%M:%S) $2: ${duration}s"; } >&2
}

# Check if running in Docker
is_docker() {
  [ -f /.dockerenv ] || grep -q docker /proc/1/cgroup 2>/dev/null || [ "${DOCKER_CONTAINER:-}" = "true" ]
}

# Environment validation
validate_environment() {
  local start_time=$(date +%s.%3N)
  log_info "Validating environment..."

  local errors=0

  # Check Node.js availability
  if ! command -v node >/dev/null 2>&1; then
    log_error "Node.js not found - required for captcha solver"
    ((errors++))
  else
    local node_version=$(node --version 2>/dev/null || echo "unknown")
    log_info "Node.js version: $node_version"
  fi

  # Check npm availability
  if ! command -v npm >/dev/null 2>&1; then
    log_error "npm not found - required for Node.js dependencies"
    ((errors++))
  else
    local npm_version=$(npm --version 2>/dev/null || echo "unknown")
    log_info "npm version: $npm_version"
  fi

  # Check Python availability
  if ! command -v python3 >/dev/null 2>&1; then
    log_error "Python3 not found - required for MCP server"
    ((errors++))
  else
    local python_version=$(python3 --version 2>/dev/null || echo "unknown")
    log_info "Python version: $python_version"
  fi

  # Validate environment variables
  local required_env_vars=("MCP_DATA_DIR" "PLAYWRIGHT_BROWSERS_PATH")
  for var in "${required_env_vars[@]}"; do
    if [ -z "${!var:-}" ]; then
      log_warn "Environment variable $var not set - using defaults"
    else
      log_info "$var=${!var}"
    fi
  done

  # Set defaults with environment detection
  if is_docker; then
    export MCP_DATA_DIR="${MCP_DATA_DIR:-/data}"
    export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-/data/ms-playwright}"
  else
    # For local development, use relative paths
    export MCP_DATA_DIR="${MCP_DATA_DIR:-./data}"
    export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-./data/ms-playwright}"
  fi
  export PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD="${PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD:-1}"

  log_timing "$start_time" "Environment validation"
  return $errors
}

# Directory and permission checks
validate_directories() {
  local start_time=$(date +%s.%3N)
  log_info "Validating directories and permissions..."

  local errors=0
  local required_dirs=("$MCP_DATA_DIR" "$PLAYWRIGHT_BROWSERS_PATH" "captcha_solver")

  for dir in "${required_dirs[@]}"; do
    if [ ! -d "$dir" ]; then
      log_info "Creating directory: $dir"
      if ! mkdir -p "$dir" 2>/dev/null; then
        log_error "Failed to create directory: $dir"
        ((errors++))
      fi
    fi

    if [ ! -w "$dir" ]; then
      log_error "Directory not writable: $dir"
      ((errors++))
    else
      log_info "Directory accessible: $dir"
    fi
  done

  # Check critical files exist
  local required_files=("college_deadlines_server.py" "captcha_solver/package.json")
  for file in "${required_files[@]}"; do
    if [ ! -f "$file" ]; then
      log_error "Required file not found: $file"
      ((errors++))
    fi
  done

  log_timing "$start_time" "Directory validation"
  return $errors
}

# Node.js dependencies check and installation
check_node_dependencies() {
  local start_time=$(date +%s.%3N)
  log_info "Checking Node.js dependencies..."

  if [ ! -d "captcha_solver/node_modules" ]; then
    log_info "Installing Node.js dependencies in captcha_solver..."
    if ! (cd captcha_solver && npm install >&2 2>&1); then
      log_error "Failed to install Node.js dependencies"
      log_timing "$start_time" "Node.js dependencies (failed)"
      return 1
    fi
  fi

  # Verify critical Node.js packages
  local packages=("playwright" "dotenv")
  for pkg in "${packages[@]}"; do
    if ! (cd captcha_solver && node -e "require('$pkg')" >/dev/null 2>&1); then
      log_error "Required Node.js package not available: $pkg"
      log_timing "$start_time" "Node.js dependencies (failed)"
      return 1
    fi
  done

  log_info "Node.js dependencies verified"
  log_timing "$start_time" "Node.js dependencies"
  return 0
}

# Browser extension validation
validate_extensions() {
  local start_time=$(date +%s.%3N)
  log_info "Validating browser extensions..."

  local extensions=("captcha_solver/viboot-extension" "captcha_solver/capmonster-extension")
  local errors=0

  for ext_dir in "${extensions[@]}"; do
    if [ ! -d "$ext_dir" ]; then
      log_error "Extension directory not found: $ext_dir"
      ((errors++))
      continue
    fi

    local manifest="$ext_dir/manifest.json"
    if [ ! -f "$manifest" ]; then
      log_error "Extension manifest not found: $manifest"
      ((errors++))
    else
      # Validate manifest is valid JSON
      if ! python3 -c "import json; json.load(open('$manifest'))" >/dev/null 2>&1; then
        log_error "Invalid manifest JSON: $manifest"
        ((errors++))
      else
        log_info "Extension validated: $ext_dir"
      fi
    fi
  done

  log_timing "$start_time" "Extension validation"
  return $errors
}

# Enhanced browser installation with retry logic and parallel checks
check_browsers() {
  local start_time=$(date +%s.%3N)
  log_info "Checking Playwright browser installation..."

  local max_retries=3
  local retry_delay=2

  # Helper function to test browser launch with comprehensive error handling
  test_python_browser() {
    timeout 30 python3 -c "
import sys, os
os.environ['PLAYWRIGHT_BROWSERS_PATH'] = '${PLAYWRIGHT_BROWSERS_PATH}'
try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        browser.close()
    print('OK', file=sys.stderr)
    sys.exit(0)
except Exception as e:
    print(f'FAIL: {e}', file=sys.stderr)
    sys.exit(1)
" 2>&1
  }

  test_node_browser() {
    (cd captcha_solver && node -e "
const { chromium } = require('playwright');
(async () => {
  try {
    const browser = await chromium.launch({ headless: true });
    await browser.close();
    console.log('OK');
    process.exit(0);
  } catch (e) {
    console.log('FAIL:', e.message);
    process.exit(1);
  }
})();
" 2>&1)
  }

  # Install Python Playwright browser with retry
  local python_ok=false
  for ((i=1; i<=max_retries; i++)); do
    if test_python_browser | grep -q "OK"; then
      python_ok=true
      log_info "Python Playwright Chromium: Available"
      break
    fi

    log_warn "Python Playwright Chromium not available (attempt $i/$max_retries)"
    if [ $i -eq $max_retries ]; then
      log_error "Failed to verify Python Playwright Chromium after $max_retries attempts"
      break
    fi

    log_info "Installing Python Playwright Chromium..."
    if ! python3 -m playwright install chromium >&2 2>&1; then
      log_error "Python Playwright installation failed"
    fi

    sleep $retry_delay
  done

  # Install Node.js Playwright browser with retry
  local node_ok=false
  for ((i=1; i<=max_retries; i++)); do
    if test_node_browser | grep -q "OK"; then
      node_ok=true
      log_info "Node.js Playwright Chromium: Available"
      break
    fi

    log_warn "Node.js Playwright Chromium not available (attempt $i/$max_retries)"
    if [ $i -eq $max_retries ]; then
      log_error "Failed to verify Node.js Playwright Chromium after $max_retries attempts"
      break
    fi

    log_info "Installing Node.js Playwright Chromium..."
    if ! (cd captcha_solver && npx playwright install chromium >&2 2>&1); then
      log_error "Node.js Playwright installation failed"
    fi

    sleep $retry_delay
  done

  # Report results
  if [ "$python_ok" = true ] && [ "$node_ok" = true ]; then
    log_info "All Playwright browsers verified successfully"
    log_timing "$start_time" "Browser verification"
    return 0
  else
    log_error "Browser verification failed - Python: $python_ok, Node.js: $node_ok"
    log_timing "$start_time" "Browser verification (failed)"
    return 1
  fi
}

# Display management with fallback support
start_display() {
  local start_time=$(date +%s.%3N)
  log_info "Starting virtual display..."

  # Check if display is already available
  if [ -n "${DISPLAY:-}" ] && command -v xdpyinfo >/dev/null 2>&1 && xdpyinfo >/dev/null 2>&1; then
    log_info "Display already available: $DISPLAY"
    log_timing "$start_time" "Display setup (existing)"
    return 0
  fi

  # Skip Xvfb if not available (e.g., macOS without X11)
  if ! command -v Xvfb >/dev/null 2>&1; then
    log_warn "Xvfb not available - running in headless mode"
    export DISPLAY=""
    log_timing "$start_time" "Display setup (headless)"
    return 0
  fi

  # Start Xvfb with comprehensive error handling
  {
    Xvfb :99 -screen 0 1280x720x24 -ac +extension GLX +render -noreset >/tmp/xvfb.log 2>&1 &
    XVFB_PID=$!
  } >&2

  # Wait for display to come up with timeout
  export DISPLAY=:99
  local timeout=10
  local count=0
  while [ $count -lt $timeout ]; do
    if command -v xdpyinfo >/dev/null 2>&1 && xdpyinfo >/dev/null 2>&1; then
      log_info "Virtual display started successfully (PID: $XVFB_PID)"
      log_timing "$start_time" "Display setup"
      return 0
    fi
    sleep 1
    ((count++))
  done

  log_warn "Failed to start virtual display within ${timeout}s - continuing in headless mode"
  export DISPLAY=""
  log_timing "$start_time" "Display setup (fallback)"
  return 0  # Don't fail startup for display issues
}

# System diagnostics and health check
run_diagnostics() {
  local start_time=$(date +%s.%3N)
  log_info "Running system diagnostics..."

  # Memory check
  if command -v free >/dev/null 2>&1; then
    local mem_info=$(free -h | awk 'NR==2{printf "Memory: %s/%s (%.1f%%)", $3,$2,$3*100/$2}')
    log_info "$mem_info"
  fi

  # Disk space check
  local disk_usage=$(df -h . 2>/dev/null | awk 'NR==2{printf "Disk: %s/%s (%s used)", $3,$2,$5}' || echo "Disk: unknown")
  log_info "$disk_usage"

  # Docker environment detection
  if is_docker; then
    log_info "Running in Docker container"
    if [ -n "${DOCKER_CONTAINER:-}" ]; then
      log_info "Docker container ID: ${DOCKER_CONTAINER}"
    fi
  else
    log_info "Running in host environment"
  fi

  # Process information
  log_info "Process PID: $$"
  log_info "Working directory: $(pwd)"
  log_info "User: $(whoami 2>/dev/null || echo 'unknown')"

  log_timing "$start_time" "System diagnostics"
}

# Comprehensive startup validation
run_startup_checks() {
  local start_time=$(date +%s.%3N)
  log_info "=== MCP Server Startup Checks ==="

  local total_errors=0

  # Run all validation steps
  validate_environment || ((total_errors += $?))
  validate_directories || ((total_errors += $?))

  # Run diagnostics (non-blocking)
  run_diagnostics

  # Check Node.js dependencies (with fallback)
  if ! check_node_dependencies; then
    log_warn "Node.js dependency check failed - some features may be limited"
    ((total_errors++))
  fi

  # Validate extensions (non-blocking)
  if ! validate_extensions; then
    log_warn "Extension validation failed - captcha solving may be affected"
  fi

  # Start display (non-blocking)
  if ! start_display; then
    log_warn "Display startup issues - continuing with headless operation"
  fi

  # Browser check (with fallback)
  if ! check_browsers; then
    log_warn "Browser verification failed - some automation features may be limited"
    ((total_errors++))
  fi

  # Report startup results
  if [ $total_errors -eq 0 ]; then
    log_info "All startup checks passed successfully"
  elif [ $total_errors -le 2 ]; then
    log_warn "Startup completed with $total_errors warnings - MCP server should function"
  else
    log_error "Startup completed with $total_errors errors - MCP server may have limited functionality"
  fi

  log_timing "$start_time" "Complete startup validation"
  return 0  # Don't fail startup for validation issues
}

# Cleanup function with enhanced error handling
cleanup() {
  log_info "Initiating cleanup sequence..."

  # Kill Xvfb if running
  if [ -n "${XVFB_PID:-}" ]; then
    if kill -0 "$XVFB_PID" 2>/dev/null; then
      log_info "Terminating virtual display (PID: $XVFB_PID)"
      kill "$XVFB_PID" 2>/dev/null || true
      sleep 1
      # Force kill if still running
      if kill -0 "$XVFB_PID" 2>/dev/null; then
        kill -9 "$XVFB_PID" 2>/dev/null || true
      fi
    fi
  fi

  # Clean up temporary files
  rm -f /tmp/xvfb.log 2>/dev/null || true

  log_info "Cleanup completed"
  exit
}

# Enhanced signal handling
trap cleanup SIGTERM SIGINT SIGQUIT

# Enhanced health check and validation before server start
final_health_check() {
  local start_time=$(date +%s.%3N)
  log_info "Running final health check before MCP server startup..."

  local health_errors=0

  # Test Python MCP server imports
  if ! python3 -c "import college_deadlines_server; print('MCP server imports OK')" >&2 2>&1; then
    log_error "MCP server import test failed"
    ((health_errors++))
  fi

  # Test credential storage system
  if ! python3 -c "from storage.credentials import shared_store; print('Credential system OK')" >&2 2>&1; then
    log_error "Credential storage system test failed"
    ((health_errors++))
  fi

  # Test Node.js automation system
  if ! node -e "const bootstrap = require('./src/browser/bootstrap'); console.log('Browser bootstrap OK');" >&2 2>&1; then
    log_error "Browser automation system test failed"
    ((health_errors++))
  fi

  # Memory availability check
  if command -v free >/dev/null 2>&1; then
    local available_mb=$(free -m | awk 'NR==2{print $7}')
    if [ "${available_mb:-0}" -lt 500 ]; then
      log_warn "Low memory available: ${available_mb}MB (recommended: 1GB+)"
    else
      log_info "Memory check passed: ${available_mb}MB available"
    fi
  fi

  # Final extension validation
  if [ ! -f "captcha_solver/viboot-extension/2.1.15_0/manifest.json" ] || [ ! -f "captcha_solver/capmonster-extension/1.14.3_0/manifest.json" ]; then
    log_error "Browser extensions missing - VTOP automation will fail"
    ((health_errors++))
  else
    log_info "Browser extensions validated"
  fi

  log_timing "$start_time" "Final health check"

  if [ $health_errors -eq 0 ]; then
    log_info "🎉 All systems ready - MCP server startup authorized"
    return 0
  else
    log_warn "⚠️ Health check found $health_errors issues - proceeding with caution"
    return $health_errors
  fi
}

# Main startup sequence
log_info "=== Enhanced MCP Server Startup ==="
log_info "Script version: 2.2 (FAST_START support)"
log_info "Timestamp: $(date)"

# FAST_START mode: minimize pre-init work to avoid MCP initialize timeouts.
# When FAST_START=1, we skip heavy validations (node deps, extensions, browsers, display)
# and launch the MCP server immediately. Post-attach diagnostics can be run via tools.
FAST_START="${FAST_START:-0}"
if [ "$FAST_START" = "1" ]; then
  log_info "FAST_START=1 detected: performing minimal startup"

  # Minimal environment + directory checks (fast, non-blocking)
  validate_environment || true
  validate_directories || true

  # Do NOT block on diagnostics, dependencies, or browser checks.
  # Users can run diagnostic tools (browser_diagnostic, validate_prerequisites, etc.) after attach.

  # Report minimal startup time so far
  STARTUP_END=$(date +%s.%3N)
  TOTAL_STARTUP_TIME=$(echo "$STARTUP_END - $STARTUP_BEGIN" | bc -l 2>/dev/null || echo "unknown")
  log_info "FAST_START: minimal startup time: ${TOTAL_STARTUP_TIME}s"
  log_info "=== Starting MCP Server (FAST_START) ==="

  export NODE_OPTIONS="--max-old-space-size=2048"
  export PYTHONUNBUFFERED=1
  exec python3 college_deadlines_server.py
fi

# Default path: comprehensive startup checks
# Run comprehensive startup checks
run_startup_checks

# Run final health check
final_health_check

# Report total startup time
STARTUP_END=$(date +%s.%3N)
TOTAL_STARTUP_TIME=$(echo "$STARTUP_END - $STARTUP_BEGIN" | bc -l 2>/dev/null || echo "unknown")
log_info "Total startup time: ${TOTAL_STARTUP_TIME}s"
log_info "=== Starting MCP Server ==="

# Set optimal environment for production
export NODE_OPTIONS="--max-old-space-size=2048"
export PYTHONUNBUFFERED=1

# Launch MCP server with clean stdout for protocol communication
exec python3 college_deadlines_server.py
