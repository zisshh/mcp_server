#!/usr/bin/env node
/**
 * Efficient login test with proper submit button handling
 * Minimal steps + guaranteed form submission
 */

require('dotenv').config();
const { chromium } = require('playwright');

async function efficientLoginTest() {
    console.log('🎯 Efficient Login Test with Submit Focus');
    console.log('=' .repeat(50));

    let context = null;
    let page = null;

    try {
        const path = require('path');

        // Extension paths
        const vibootExtensionPath = path.join(__dirname, 'captcha_solver', 'viboot-extension', '2.1.15_0');
        const capmonsterExtensionPath = path.join(__dirname, 'captcha_solver', 'capmonster-extension', '1.14.3_0');
        const userDataDir = path.join(__dirname, 'captcha_solver', 'browser-profile');

        console.log('🎭 Launching browser...');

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

        // MINIMAL NAVIGATION - just get to login page quickly
        console.log('🚀 Quick navigation to login...');

        // Go to homepage
        await page.goto('https://vtop.vit.ac.in', { waitUntil: 'domcontentloaded', timeout: 30000 });

        // Click login button quickly
        await page.click('button[type="submit"].btn.btn-primary.fw-bold');

        // Wait for login page
        await page.waitForLoadState('networkidle');

        console.log('✅ On login page');

        // GET CREDENTIALS
        const username = process.env.VTOP_USERNAME;
        const password = process.env.VTOP_PASSWORD;

        if (!username || !password) {
            throw new Error('Credentials required: VTOP_USERNAME and VTOP_PASSWORD');
        }

        // FILL FORM EFFICIENTLY
        console.log('📝 Filling form...');

        await page.fill('input[name="username"]', username);
        console.log(`✅ Username: ${username}`);

        await page.fill('input[name="password"]', password);
        console.log('✅ Password filled');

        // CAPTCHA HANDLING
        try {
            const captchaField = page.locator('input[name="captchaStr"]');
            if (await captchaField.isVisible({ timeout: 3000 })) {
                console.log('🎯 Captcha field found - letting extensions handle it...');

                // Give extensions time to solve captcha
                await page.waitForTimeout(5000);

                const captchaValue = await captchaField.inputValue();
                if (captchaValue) {
                    console.log(`✅ Captcha solved: ${captchaValue}`);
                } else {
                    console.log('⚠️  Extensions may still be processing captcha...');
                }
            }
        } catch (e) {
            console.log('ℹ️  No captcha or already solved');
        }

        // PAUSE FOR INSPECTION
        console.log('🔍 Form filled - ready for submit. Check browser state:');
        console.log('   - Form fields should be filled');
        console.log('   - Extensions should be active');
        console.log('   - Captcha should be solved (if present)');

        await page.pause(); // INSPECT BEFORE SUBMIT

        // SUBMIT FORM - THE CRITICAL PART!
        console.log('🚀 SUBMITTING FORM...');
        console.log('📋 Trying all possible submit methods:');

        let submitSuccess = false;

        // Method 1: Standard submit button
        try {
            console.log('   Method 1: Looking for submit button...');
            const submitBtn = page.locator('button[type="submit"]').first();

            if (await submitBtn.isVisible({ timeout: 2000 })) {
                console.log('   ✅ Found submit button - clicking...');
                await submitBtn.click();
                console.log('   🎯 SUBMIT CLICKED!');
                submitSuccess = true;
            }
        } catch (e) {
            console.log('   ❌ Method 1 failed');
        }

        // Method 2: Form submission (if button click failed)
        if (!submitSuccess) {
            try {
                console.log('   Method 2: Direct form submission...');
                await page.evaluate(() => {
                    const form = document.querySelector('form');
                    if (form) {
                        form.submit();
                        return true;
                    }
                    return false;
                });
                console.log('   ✅ Form submitted directly!');
                submitSuccess = true;
            } catch (e) {
                console.log('   ❌ Method 2 failed');
            }
        }

        // Method 3: Enter key (if other methods failed)
        if (!submitSuccess) {
            try {
                console.log('   Method 3: Pressing Enter key...');
                await page.press('input[name="password"]', 'Enter');
                console.log('   ✅ Enter key pressed!');
                submitSuccess = true;
            } catch (e) {
                console.log('   ❌ Method 3 failed');
            }
        }

        if (!submitSuccess) {
            throw new Error('❌ ALL SUBMIT METHODS FAILED!');
        }

        // WAIT FOR RESPONSE
        console.log('⏳ Waiting for login response...');
        await page.waitForTimeout(8000);

        const finalUrl = page.url();
        console.log(`📋 Final URL: ${finalUrl}`);

        // ANALYZE RESULT
        if (finalUrl.includes('/login')) {
            console.log('⚠️  Still on login page - checking for issues...');

            // Look for error messages
            const pageContent = await page.content();
            const hasError = pageContent.toLowerCase().includes('invalid') ||
                           pageContent.toLowerCase().includes('error') ||
                           pageContent.toLowerCase().includes('incorrect');

            if (hasError) {
                console.log('❌ Login failed - credentials may be incorrect or captcha unsolved');
            } else {
                console.log('🤔 No error found - may need more time or different handling');
            }

        } else {
            console.log('🎉 SUCCESS! Redirected away from login page');
            console.log('✅ Login appears successful!');

            // Get session info
            const cookies = await context.cookies();
            const jsession = cookies.find(c => c.name === 'JSESSIONID');
            if (jsession) {
                console.log(`🍪 Session: ${jsession.value.substring(0, 20)}...`);
            }
        }

        // FINAL INSPECTION
        console.log('🔍 Final state inspection - check login result');
        await page.pause();

    } catch (error) {
        console.error('❌ Test failed:', error.message);

        if (page) {
            console.log('📋 Debug info:');
            console.log(`   URL: ${page.url()}`);

            // Check what submit buttons exist
            try {
                const buttons = await page.$$('button, input[type="submit"]');
                console.log(`   Buttons found: ${buttons.length}`);

                for (let i = 0; i < buttons.length; i++) {
                    const btn = buttons[i];
                    const type = await btn.getAttribute('type');
                    const text = await btn.textContent();
                    console.log(`   Button ${i+1}: type="${type}", text="${text?.trim()}"`);
                }
            } catch (e) {
                console.log('   Could not analyze buttons');
            }
        }

    } finally {
        if (context) {
            console.log('🧹 Cleaning up...');
            await context.close();
        }
    }
}

if (require.main === module) {
    efficientLoginTest().catch(console.error);
}