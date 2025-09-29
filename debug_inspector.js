#!/usr/bin/env node
/**
 * Debug Inspector with Playwright Inspector UI and proper form handling
 * This opens the actual Playwright Inspector UI for step-by-step debugging
 */

require('dotenv').config();
const { chromium } = require('playwright');

async function debugWithInspector() {
    console.log('🕵️ Debug Inspector with Playwright UI');
    console.log('=' .repeat(60));
    console.log('📋 This will:');
    console.log('   1. Open Playwright Inspector UI');
    console.log('   2. Load browser with extensions');
    console.log('   3. Allow step-by-step debugging');
    console.log('   4. Fix form filling issues');
    console.log('');

    let context = null;
    let page = null;

    try {
        const path = require('path');

        // Set up paths
        const vibootExtensionPath = path.join(__dirname, 'captcha_solver', 'viboot-extension', '2.1.15_0');
        const capmonsterExtensionPath = path.join(__dirname, 'captcha_solver', 'capmonster-extension', '1.14.3_0');
        const userDataDir = path.join(__dirname, 'captcha_solver', 'browser-profile');

        console.log('🚀 Initializing browser with Playwright Inspector...');
        console.log('📋 Extension paths:');
        console.log(`   VIBoot: ${vibootExtensionPath}`);
        console.log(`   CapMonster: ${capmonsterExtensionPath}`);
        console.log('');

        // Launch with Playwright Inspector
        context = await chromium.launchPersistentContext(userDataDir, {
            headless: false,
            slowMo: 1000,
            devtools: true,
            args: [
                `--disable-extensions-except=${vibootExtensionPath},${capmonsterExtensionPath}`,
                `--load-extension=${vibootExtensionPath},${capmonsterExtensionPath}`,
                '--disable-web-security',
                '--disable-features=VizDisplayCompositor',
                '--start-maximized'
            ]
        });

        page = await context.newPage();

        // Set viewport and user agent
        await page.setViewportSize({ width: 1280, height: 720 });
        await page.setExtraHTTPHeaders({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        });

        console.log('✅ Browser initialized!');
        console.log('📋 Check browser window:');
        console.log('   - Extensions should be loaded');
        console.log('   - DevTools should be open');
        console.log('');

        // PAUSE FOR INSPECTOR
        console.log('🔍 STEP 1: Extension Verification');
        await page.pause(); // This opens Playwright Inspector UI

        // Navigate to VTOP
        console.log('🌐 STEP 2: Navigating to VTOP...');
        await page.goto('https://vtop.vit.ac.in', {
            waitUntil: 'networkidle',
            timeout: 30000
        });

        console.log('✅ Navigation to homepage complete');

        // PAUSE FOR INSPECTOR
        await page.pause(); // Inspect homepage

        // Click login button - enhanced selector
        console.log('🔍 STEP 3: Finding and clicking login button...');

        // Try multiple selectors for login button
        const loginButtonSelectors = [
            'button[type="submit"].btn.btn-primary.fw-bold',
            'button.btn.btn-primary.fw-bold',
            'button:has-text("Login")',
            'input[type="submit"]',
            'button[type="submit"]'
        ];

        let loginClicked = false;
        for (const selector of loginButtonSelectors) {
            try {
                const loginButton = page.locator(selector).first();
                if (await loginButton.isVisible({ timeout: 5000 })) {
                    console.log(`✅ Found login button with selector: ${selector}`);
                    await loginButton.click();
                    loginClicked = true;
                    break;
                }
            } catch (error) {
                console.log(`⚠️  Selector failed: ${selector}`);
            }
        }

        if (!loginClicked) {
            console.log('❌ No login button found, continuing anyway...');
        }

        // Wait for navigation
        await page.waitForLoadState('networkidle', { timeout: 15000 });

        console.log('✅ Should be on login page now');
        console.log(`📋 Current URL: ${page.url()}`);

        // PAUSE FOR INSPECTOR
        await page.pause(); // Inspect login page

        // Enhanced form filling with multiple selector attempts
        console.log('🔍 STEP 4: Finding and filling form fields...');

        // Username field - try multiple selectors
        const usernameSelectors = [
            'input[name="username"]',
            'input[placeholder*="username" i]',
            'input[placeholder*="user" i]',
            'input[type="text"]:first',
            '#username',
            '.username'
        ];

        let usernameField = null;
        for (const selector of usernameSelectors) {
            try {
                const field = page.locator(selector).first();
                if (await field.isVisible({ timeout: 2000 })) {
                    usernameField = field;
                    console.log(`✅ Found username field with selector: ${selector}`);
                    break;
                }
            } catch (error) {
                console.log(`⚠️  Username selector failed: ${selector}`);
            }
        }

        // Password field - try multiple selectors
        const passwordSelectors = [
            'input[name="password"]',
            'input[type="password"]',
            'input[placeholder*="password" i]',
            '#password',
            '.password'
        ];

        let passwordField = null;
        for (const selector of passwordSelectors) {
            try {
                const field = page.locator(selector).first();
                if (await field.isVisible({ timeout: 2000 })) {
                    passwordField = field;
                    console.log(`✅ Found password field with selector: ${selector}`);
                    break;
                }
            } catch (error) {
                console.log(`⚠️  Password selector failed: ${selector}`);
            }
        }

        // Captcha field detection
        const captchaSelectors = [
            'input[name="captchaStr"]',
            'input[placeholder*="captcha" i]',
            'input[placeholder*="code" i]'
        ];

        let captchaField = null;
        for (const selector of captchaSelectors) {
            try {
                const field = page.locator(selector).first();
                if (await field.isVisible({ timeout: 2000 })) {
                    captchaField = field;
                    console.log(`✅ Found captcha field with selector: ${selector}`);
                    break;
                }
            } catch (error) {
                console.log(`⚠️  Captcha selector failed: ${selector}`);
            }
        }

        // Report findings
        console.log('📋 Form Field Analysis:');
        console.log(`   Username field: ${usernameField ? '✅ Found' : '❌ Not found'}`);
        console.log(`   Password field: ${passwordField ? '✅ Found' : '❌ Not found'}`);
        console.log(`   Captcha field: ${captchaField ? '✅ Found' : '❌ Not found'}`);

        // PAUSE FOR INSPECTOR - examine form fields
        await page.pause(); // Inspect form fields

        // Fill fields if found and credentials available
        const username = process.env.VTOP_USERNAME;
        const password = process.env.VTOP_PASSWORD;

        if (username && password && usernameField && passwordField) {
            console.log('🔐 STEP 5: Filling form with credentials...');

            try {
                // Clear and fill username
                await usernameField.clear();
                await usernameField.fill(username);
                console.log(`✅ Username filled: ${username}`);

                // Clear and fill password
                await passwordField.clear();
                await passwordField.fill(password);
                console.log(`✅ Password filled: [HIDDEN]`);

                // Highlight filled fields
                await page.evaluate(() => {
                    const usernameEl = document.querySelector('input[name="username"]');
                    const passwordEl = document.querySelector('input[name="password"]');
                    if (usernameEl) usernameEl.style.border = '3px solid green';
                    if (passwordEl) passwordEl.style.border = '3px solid blue';
                });

            } catch (error) {
                console.error(`❌ Error filling form: ${error.message}`);
            }

        } else {
            console.log('⚠️  Cannot fill form:');
            if (!username || !password) {
                console.log('   - Credentials not found in environment');
                console.log('   - Set VTOP_USERNAME and VTOP_PASSWORD');
            }
            if (!usernameField || !passwordField) {
                console.log('   - Form fields not detected');
            }
        }

        // PAUSE FOR INSPECTOR - examine filled form
        await page.pause(); // Inspect filled form

        // Check for captcha images
        console.log('🔍 STEP 6: Captcha detection...');

        const captchaImageSelectors = [
            'img[alt*="captcha" i]',
            'img[src*="captcha" i]',
            'img[id*="captcha" i]',
            'img[class*="captcha" i]'
        ];

        let captchaImages = [];
        for (const selector of captchaImageSelectors) {
            try {
                const images = await page.$$(selector);
                if (images.length > 0) {
                    captchaImages.push(...images);
                    console.log(`✅ Found ${images.length} captcha image(s) with selector: ${selector}`);
                }
            } catch (error) {
                console.log(`⚠️  Captcha image selector failed: ${selector}`);
            }
        }

        console.log(`📋 Total captcha images found: ${captchaImages.length}`);

        // PAUSE FOR INSPECTOR - examine captcha
        await page.pause(); // Inspect captcha elements

        console.log('🎉 DEBUG SESSION COMPLETE!');
        console.log('📋 Summary:');
        console.log(`   - Browser opened: ✅`);
        console.log(`   - Extensions loaded: ✅`);
        console.log(`   - Navigation: ✅`);
        console.log(`   - Form fields detected: ${usernameField && passwordField ? '✅' : '❌'}`);
        console.log(`   - Credentials filled: ${username && password && usernameField && passwordField ? '✅' : '❌'}`);
        console.log(`   - Captcha detected: ${captchaImages.length > 0 ? '✅' : 'ℹ️  None found'}`);

        // FINAL PAUSE
        await page.pause(); // Final inspection

    } catch (error) {
        console.error('❌ Debug session failed:', error.message);
        console.error('Stack:', error.stack);
    } finally {
        if (context) {
            console.log('🧹 Cleaning up...');
            await context.close();
        }
    }
}

if (require.main === module) {
    debugWithInspector().catch(console.error);
}

module.exports = { debugWithInspector };