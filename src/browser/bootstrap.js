// Browser bootstrap helper for launching Chromium with unpacked extensions
const path = require('node:path');
const fs = require('node:fs');
const { chromium } = require('playwright');

function exists(p) {
  try { return fs.existsSync(p); } catch { return false; }
}

function resolveExtensionPaths() {
  const repoRoot = path.resolve(__dirname, '..', '..');

  // Docker-compatible extension paths (guaranteed to exist in Docker build)
  const vibootDocker = path.join(repoRoot, 'captcha_solver', 'viboot-extension', '2.1.15_0');
  const capmonsterDocker = path.join(repoRoot, 'captcha_solver', 'capmonster-extension', '1.14.3_0');

  // Preferred locations for local development
  const vibootPref = path.join(repoRoot, 'extensions', 'viboot');
  const capmonsterPref = path.join(repoRoot, 'extensions', 'capmonster-cloud');

  // Check for Docker environment (prioritize Docker paths)
  const isDocker = process.env.MCP_DATA_DIR === '/data' || process.env.PLAYWRIGHT_BROWSERS_PATH === '/data/ms-playwright';

  let viboot, capmonster;

  if (isDocker) {
    // In Docker, use guaranteed paths first
    viboot = exists(vibootDocker) ? vibootDocker : (exists(vibootPref) ? vibootPref : vibootDocker);
    capmonster = exists(capmonsterDocker) ? capmonsterDocker : (exists(capmonsterPref) ? capmonsterPref : capmonsterDocker);
  } else {
    // In local development, prefer extensions/ directory
    viboot = exists(vibootPref) ? vibootPref : vibootDocker;
    capmonster = exists(capmonsterPref) ? capmonsterPref : capmonsterDocker;
  }

  // Validate manifests to avoid launching with broken paths
  const vibootManifest = path.join(viboot, 'manifest.json');
  const capManifest = path.join(capmonster, 'manifest.json');

  if (!exists(vibootManifest)) {
    throw new Error(`VIBoot extension manifest not found at ${vibootManifest}. Checked paths: ${vibootPref}, ${vibootDocker}`);
  }
  if (!exists(capManifest)) {
    throw new Error(`CapMonster extension manifest not found at ${capManifest}. Checked paths: ${capmonsterPref}, ${capmonsterDocker}`);
  }

  console.log(`🔧 Extension paths resolved - VIBoot: ${viboot}, CapMonster: ${capmonster}`);
  return { vibootPath: viboot, capmonsterPath: capmonster };
}

async function startBrowserWithExtensions(opts = {}) {
  const dataDir = opts.dataDir || (process.env.MCP_DATA_DIR ? path.join(process.env.MCP_DATA_DIR, 'chrome-profile') : path.join(__dirname, '..', '..', 'captcha_solver', 'browser-profile'));
  const { vibootPath, capmonsterPath } = opts.vibootPath && opts.capmonsterPath
    ? { vibootPath: opts.vibootPath, capmonsterPath: opts.capmonsterPath }
    : resolveExtensionPaths();

  const forceHeadless = !!opts.forceHeadless;

  // Headless fallback mode: use non-persistent headless context without extensions
  if (forceHeadless) {
    console.log('🪶 Headless fallback enabled for diagnostics (no extension UI)');
    const browser = await chromium.launch({
      headless: true,
      args: [
        '--headless=new',
        '--no-sandbox',
        '--disable-dev-shm-usage',
        '--disable-gpu',
      ],
    });
    const ctx = await browser.newContext({
      locale: 'en-US',
      timezoneId: 'Asia/Kolkata',
      viewport: { width: 1280, height: 800 },
      userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    });
    // Monkey-patch backgroundPages() to exist and return [] for compatibility
    if (typeof ctx.backgroundPages !== 'function') {
      ctx.backgroundPages = () => [];
    }
    console.log('✅ Headless Chromium launched (extensions not active)');
    return ctx;
  }

  // Enhanced browser arguments for Docker and production reliability
  const args = [
    `--disable-extensions-except=${vibootPath},${capmonsterPath}`,
    `--load-extension=${vibootPath},${capmonsterPath}`,
    '--no-sandbox',
    '--disable-dev-shm-usage',
    '--disable-setuid-sandbox',
    '--disable-gpu',
    '--disable-background-timer-throttling',
    '--disable-backgrounding-occluded-windows',
    '--disable-renderer-backgrounding',
    '--disable-features=TranslateUI',
    '--disable-ipc-flooding-protection',
    '--lang=en-US,en',
    '--force-color-profile=srgb',
    '--memory-pressure-off',
    '--max_old_space_size=4096',
  ];

  // Create data directory if it doesn't exist
  if (!exists(dataDir)) {
    try {
      require('fs').mkdirSync(dataDir, { recursive: true });
      console.log(`📁 Created browser profile directory: ${dataDir}`);
    } catch (err) {
      console.warn(`⚠️ Could not create browser profile directory: ${err.message}`);
    }
  }

  console.log(`🚀 Launching Chromium with extensions from ${dataDir}`);

  const ctx = await chromium.launchPersistentContext(dataDir, {
    headless: false, // extensions require headful
    args,
    locale: 'en-US',
    timezoneId: 'Asia/Kolkata',
    viewport: { width: 1280, height: 800 },
    userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    permissions: ['clipboard-read', 'clipboard-write'],
    // Enhanced browser context options for reliability
    ignoreHTTPSErrors: true,
    bypassCSP: true,
    // Memory optimization
    devtools: false,
  });

  console.log(`✅ Browser launched successfully with ${ctx.backgroundPages().length} background pages`);
  return ctx;
}

module.exports = {
  startBrowserWithExtensions,
  resolveExtensionPaths,
};
