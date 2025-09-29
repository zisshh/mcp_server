// Extension helpers for CapMonster Cloud key persistence
const { setTimeout: delay } = require('node:timers/promises');
const path = require('node:path');
const fs = require('node:fs');
const crypto = require('node:crypto');
// Pull in extension path resolver to locate manifests reliably
const { resolveExtensionPaths } = require('./bootstrap');

async function discoverExtensionIdByBackground(context, hint = 'capmonster') {
  try {
    const pages = context.backgroundPages();
    for (const bg of pages) {
      const url = bg.url(); // chrome-extension://<id>/_generated_background_page.html OR background.html
      const m = url.match(/^chrome-extension:\/\/([a-p]{32})\//);
      const title = await bg.title().catch(() => '');
      const lc = (title || '').toLowerCase();
      if (m && (lc.includes(hint) || url.toLowerCase().includes(hint))) {
        return m[1];
      }
    }
  } catch {}
  return null;
}

async function setCapmonsterKeyViaOptions(context, extId, apiKey) {
  const page = await context.newPage();
  try {
    const optionsUrl = `chrome-extension://${extId}/options.html`;
    await page.goto(optionsUrl, { waitUntil: 'load', timeout: 15000 });

    // common selectors guess
    const input = await page.$('input[name="apiKey"], input#apiKey, input[name="apikey"], input#apikey');
    if (input) {
      await input.fill(apiKey);
      const saveBtn = await page.$('button:has-text("Save"), button#save, button:has-text("Apply")');
      if (saveBtn) await saveBtn.click().catch(() => {});
      await delay(500);
      return true;
    }
    // fallback: try direct chrome.storage injection
    await page.evaluate((key) => {
      // @ts-ignore
      chrome?.storage?.local?.set?.({ CAPMONSTER_API_KEY: key });
    }, apiKey);
    await delay(300);
    return true;
  } catch {
    return false;
  } finally {
    await page.close().catch(() => {});
  }
}

async function readCapmonsterKey(context, extId) {
  const page = await context.newPage();
  try {
    const optionsUrl = `chrome-extension://${extId}/options.html`;
    await page.goto(optionsUrl, { waitUntil: 'load', timeout: 15000 });
    const val = await page.evaluate(() => {
      return new Promise((resolve) => {
        try {
          // @ts-ignore
          chrome.storage.local.get(['CAPMONSTER_API_KEY', 'apiKey', 'apikey'], (res) => {
            resolve(res?.CAPMONSTER_API_KEY || res?.apiKey || res?.apikey || '');
          });
        } catch {
          resolve('');
        }
      });
    });
    return typeof val === 'string' ? val : '';
  } catch {
    return '';
  } finally {
    await page.close().catch(() => {});
  }
}

async function ensureCapmonsterKey(context, apiKey) {
  if (!apiKey) throw new Error('CAPMONSTER_API_KEY missing');

  let extId = await discoverExtensionIdByBackground(context, 'capmonster');
  if (!extId && process.env.CAPMONSTER_EXT_ID) {
    extId = process.env.CAPMONSTER_EXT_ID;
  }
  // Fallback: deterministically compute extension ID from manifest public key
  if (!extId) {
    try {
      const { capmonsterPath } = resolveExtensionPaths();
      const manifestPath = path.join(capmonsterPath, 'manifest.json');
      const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf-8'));
      const keyBase64 = manifest && manifest.key;
      if (keyBase64) {
        const pubkey = Buffer.from(String(keyBase64), 'base64');
        const digest = crypto.createHash('sha256').update(pubkey).digest();
        // Chrome extension ID: first 16 bytes of SHA-256, map nibbles 0..15 -> 'a'..'p'
        const alphabet = 'abcdefghijklmnop';
        let id = '';
        for (let i = 0; i < 16; i++) {
          const byte = digest[i];
          id += alphabet[(byte >> 4) & 0x0f];
          id += alphabet[byte & 0x0f];
        }
        if (/^[a-p]{32}$/.test(id)) {
          extId = id;
        }
      }
    } catch {}
  }
  if (!extId) {
    throw new Error('Unable to detect CapMonster extension ID; set CAPMONSTER_EXT_ID');
  }

  const existing = await readCapmonsterKey(context, extId);
  if (existing && existing.trim() === apiKey.trim()) {
    return { extId, updated: false, ok: true };
  }

  const ok = await setCapmonsterKeyViaOptions(context, extId, apiKey);
  return { extId, updated: !!ok, ok };
}

module.exports = {
  ensureCapmonsterKey,
  discoverExtensionIdByBackground,
  readCapmonsterKey,
};
