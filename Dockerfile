# Revert to Python slim base and install all deps (slower but reliable)
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Set build timeout and optimization variables
ARG BUILDKIT_STEP_TIMEOUT=3600
ENV DOCKER_BUILDKIT_STEP_TIMEOUT=3600
ENV BUILDKIT_PROGRESS=plain

# Set Python unbuffered mode and Node.js settings
ENV PYTHONUNBUFFERED=1
ENV NODE_ENV=production
ENV DISPLAY=:99
ENV MCP_DATA_DIR=/data
ENV PLAYWRIGHT_BROWSERS_PATH=/data/ms-playwright
# Ensure Playwright uses the custom browser path consistently
ENV PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1

# Install basic system dependencies first
RUN apt-get update && apt-get install -y \
    curl \
    wget \
    gnupg \
    lsb-release \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Install Node.js 18.x
RUN curl -fsSL https://deb.nodesource.com/setup_18.x | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*

# Install Google Chrome stable
RUN wget -q -O - https://dl.google.com/linux/linux_signing_key.pub | gpg --dearmor -o /usr/share/keyrings/googlechrome-linux-keyring.gpg \
    && sh -c 'echo "deb [arch=amd64 signed-by=/usr/share/keyrings/googlechrome-linux-keyring.gpg] http://dl.google.com/linux/chrome/deb/ stable main" >> /etc/apt/sources.list.d/google.list' \
    && apt-get update \
    && apt-get install -y google-chrome-stable \
    && rm -rf /var/lib/apt/lists/*

# Install development and utility packages
RUN apt-get update && apt-get install -y \
    dnsutils \
    iputils-ping \
    build-essential \
    git \
    && rm -rf /var/lib/apt/lists/*

# Install virtual display support
RUN apt-get update && apt-get install -y \
    xvfb \
    x11vnc \
    fluxbox \
    && rm -rf /var/lib/apt/lists/*

# Install fonts for captcha recognition
RUN apt-get update && apt-get install -y \
    fonts-liberation \
    fonts-dejavu-core \
    fonts-freefont-ttf \
    && apt-get install -y fonts-noto-color-emoji || true \
    && apt-get install -y fonts-noto || true \
    && rm -rf /var/lib/apt/lists/* \
    && fc-cache -fv

# Install core browser automation dependencies
RUN apt-get update && apt-get install -y \
    libnss3-dev \
    libatk-bridge2.0-dev \
    libgtk-3-dev \
    libgbm-dev \
    && rm -rf /var/lib/apt/lists/*

# Install additional browser dependencies (with fallbacks)
RUN apt-get update && apt-get install -y \
    libdrm2 \
    libatspi2.0-0 \
    libgtk-3-0 \
    libgdk-pixbuf2.0-0 \
    libasound2 \
    libxss1 \
    libxrandr2 \
    && apt-get install -y libu2f-udev || true \
    && apt-get install -y libvulkan1 || true \
    && rm -rf /var/lib/apt/lists/*

# Copy Python requirements first for better caching
COPY requirements.txt .

# Copy package.json for Node.js dependencies
COPY package.json .

# Install Python dependencies
RUN pip3 install --no-cache-dir -r requirements.txt

# Use vendored node_modules to avoid network fetch inside Docker build
COPY node_modules/ ./node_modules/
COPY captcha_solver/node_modules/ ./captcha_solver/node_modules/

# Copy all server code and automation scripts
COPY college_deadlines_server.py .
COPY captcha_bridge.py .
COPY vtop_assignments_automation.js .
COPY browser_diagnostics.py .
COPY start_with_display.sh .
COPY storage/ ./storage/
COPY captcha_solver/ ./captcha_solver/
COPY extensions/ ./extensions/
COPY src/ ./src/

# Create non-root user and browser profile directory
RUN useradd -m -u 1000 mcpuser || true && \
    mkdir -p /app/captcha_solver/browser-profile && \
    mkdir -p /data/chrome-profile && \
    mkdir -p /data/ms-playwright && \
    mkdir -p /data && \
    chmod +x /app/start_with_display.sh && \
    chmod 755 /data /data/chrome-profile /data/ms-playwright && \
    chown -R mcpuser:mcpuser /app /data

# Switch to non-root user
USER mcpuser

# Install system dependencies for Playwright browsers as root
USER root
RUN python -m playwright install-deps chromium && \
    cd /app/captcha_solver && \
    npx playwright install-deps chromium

# Create browser directory with proper permissions as root
RUN mkdir -p /data/ms-playwright && \
    chmod 755 /data/ms-playwright && \
    chown -R mcpuser:mcpuser /data

# Switch to mcpuser for browser installation
USER mcpuser

# Install Playwright browsers with validation and debugging
RUN export PLAYWRIGHT_BROWSERS_PATH=/data/ms-playwright && \
    echo "🔧 Environment check before installation:" && \
    echo "PLAYWRIGHT_BROWSERS_PATH=$PLAYWRIGHT_BROWSERS_PATH" && \
    echo "User: $(whoami)" && \
    echo "Working directory: $(pwd)" && \
    ls -la /data/ && \
    echo "🔧 Installing Python Playwright browsers..." && \
    python -m playwright install chromium 2>&1 && \
    echo "🔧 Installing Node.js Playwright browsers..." && \
    cd captcha_solver && \
    export PLAYWRIGHT_BROWSERS_PATH=/data/ms-playwright && \
    npx playwright install chromium 2>&1 && \
    cd .. && \
    echo "📋 Browser installation summary:" && \
    ls -la /data/ms-playwright/ 2>/dev/null || echo "Browser directory not found" && \
    find /data/ms-playwright -name "chrome*" -type f 2>/dev/null | head -5 || echo "Chrome binaries not found"

# Basic browser and extension validation
RUN export PLAYWRIGHT_BROWSERS_PATH=/data/ms-playwright && \
    echo "🧪 Validating browser installations..." && \
    ls -la /data/ms-playwright/ && \
    echo "🧪 Validating browser extensions..." && \
    test -f "captcha_solver/viboot-extension/2.1.15_0/manifest.json" && echo "✅ VIBoot extension found" || echo "⚠️ VIBoot extension missing" && \
    test -f "captcha_solver/capmonster-extension/1.14.3_0/manifest.json" && echo "✅ CapMonster extension found" || echo "⚠️ CapMonster extension missing" && \
    echo "🧪 Validating bootstrap script..." && \
    node -c "src/browser/bootstrap.js" && echo "✅ Extension bootstrap validated" || echo "⚠️ Bootstrap validation skipped" && \
    echo "🎉 Docker build validation completed!"

# Set optimal runtime environment variables
ENV NODE_OPTIONS="--max-old-space-size=2048"
ENV PYTHONUNBUFFERED=1
ENV PLAYWRIGHT_SKIP_BROWSER_GC=1

# Add health check for container monitoring
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
  CMD python3 -c "import college_deadlines_server; print('MCP server healthy')" || exit 1

# Persist credentials across container runs by default; override with bind mount
VOLUME ["/data"]

# Start virtual display quietly and run MCP server (stdout reserved for MCP)
CMD ["/bin/bash", "-lc", "./start_with_display.sh"]
