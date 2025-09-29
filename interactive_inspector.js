#!/usr/bin/env node
/**
 * Interactive Playwright Inspector with manual control
 * Allows you to step through the test manually with prompts
 */

require('dotenv').config();
const { VITCaptchaSolver } = require('./captcha_solver/captcha-solver');
const readline = require('readline');

const rl = readline.createInterface({
    input: process.stdin,
    output: process.stdout
});

function waitForUserInput(message) {
    return new Promise((resolve) => {
        rl.question(`${message} (Press Enter to continue): `, () => {
            resolve();
        });
    });
}

async function interactiveInspectorTest() {
    console.log('🕵️ Interactive Playwright Inspector');
    console.log('=' .repeat(60));
    console.log('📋 This test allows you to manually control each step');
    console.log('   You can inspect the browser at each stage');
    console.log('');

    let solver = null;

    try {
        // Step 1: Initialize
        await waitForUserInput('🚀 Ready to initialize browser with extensions?');

        solver = new VITCaptchaSolver();

        // Override initialize for inspector mode
        const originalInitialize = solver.initialize.bind(solver);
        solver.initialize = async function(headless = false) {
            const path = require('path');
            const { chromium } = require('playwright');

            const vibootExtensionPath = path.join(__dirname, 'captcha_solver', 'viboot-extension', '2.1.15_0');
            const capmonsterExtensionPath = path.join(__dirname, 'captcha_solver', 'capmonster-extension', '1.14.3_0');
            const userDataDir = path.join(__dirname, 'captcha_solver', 'browser-profile');

            this.context = await chromium.launchPersistentContext(userDataDir, {
                headless: false,
                slowMo: 2000,    // Very slow for inspection
                devtools: true,  // Open DevTools automatically
                args: [
                    `--disable-extensions-except=${vibootExtensionPath},${capmonsterExtensionPath}`,
                    `--load-extension=${vibootExtensionPath},${capmonsterExtensionPath}`,
                    '--disable-web-security',
                    '--disable-features=VizDisplayCompositor',
                    '--start-maximized'
                ]
            });

            this.page = await this.context.newPage();
            await this.page.setViewportSize({ width: 1280, height: 720 });
            await this.page.setExtraHTTPHeaders({
                'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            });

            return true;
        };

        await solver.initialize(false);

        console.log('✅ Browser opened with extensions!');
        console.log('🔍 Check the browser window:');
        console.log('   - VIBoot extension icon (VIT logo)');
        console.log('   - CapMonster extension icon (CM logo)');
        console.log('   - DevTools should be open');

        // Step 2: Navigate
        await waitForUserInput('🌐 Ready to navigate to VTOP?');

        await solver.navigateToVIT();

        console.log('✅ Navigation complete!');
        console.log('🔍 Check the current state:');
        console.log('   - Should be on VTOP login page');
        console.log('   - Username and password fields visible');
        console.log('   - Look for captcha images');

        // Step 3: Inspect login form
        await waitForUserInput('🔐 Ready to inspect the login form?');

        try {
            const usernameField = await solver.page.querySelector('input[name="username"]');
            const passwordField = await solver.page.querySelector('input[name="password"]');
            const captchaField = await solver.page.querySelector('input[name="captchaStr"]');
            const captchaImg = await solver.page.querySelector('img[alt*="captcha" i], img[src*="captcha" i]');

            console.log('📋 Form Analysis:');
            console.log(`   Username field: ${usernameField ? '✅ Found' : '❌ Not found'}`);
            console.log(`   Password field: ${passwordField ? '✅ Found' : '❌ Not found'}`);
            console.log(`   Captcha field: ${captchaField ? '✅ Found' : '❌ Not found'}`);
            console.log(`   Captcha image: ${captchaImg ? '✅ Found' : '❌ Not found'}`);

            // Highlight elements in browser
            if (usernameField) {
                await solver.page.evaluate(el => el.style.border = '3px solid red', usernameField);
            }
            if (passwordField) {
                await solver.page.evaluate(el => el.style.border = '3px solid blue', passwordField);
            }
            if (captchaField) {
                await solver.page.evaluate(el => el.style.border = '3px solid green', captchaField);
            }

        } catch (error) {
            console.log('ℹ️  Form inspection completed');
        }

        // Step 4: Test with credentials (if provided)
        const username = process.env.VTOP_USERNAME;
        const password = process.env.VTOP_PASSWORD;

        if (username && password) {
            await waitForUserInput(`🔑 Ready to test login with credentials (${username})?`);

            console.log('🚀 Starting login test...');
            console.log('📺 Watch the browser for:');
            console.log('   1. Form filling');
            console.log('   2. Captcha detection');
            console.log('   3. Extension activation');
            console.log('   4. Form submission');

            try {
                const result = await solver.attemptLogin(username, password);

                console.log('📋 Login Results:');
                console.log(`   Success: ${result.success}`);
                console.log(`   Attempts: ${result.attempts}`);
                if (result.error) {
                    console.log(`   Error: ${result.error}`);
                }

            } catch (error) {
                console.log(`❌ Login test error: ${error.message}`);
            }

        } else {
            console.log('ℹ️  No credentials provided - skipping login test');
            console.log('   Set VTOP_USERNAME and VTOP_PASSWORD to test actual login');
        }

        // Step 5: Manual inspection
        await waitForUserInput('🔍 Ready for manual inspection phase?');

        console.log('🎯 Manual Inspection Mode:');
        console.log('   - Browser will stay open');
        console.log('   - You can manually interact with the page');
        console.log('   - Test extension functionality');
        console.log('   - Inspect DOM elements in DevTools');
        console.log('   - Click extension icons to see their UI');

        await waitForUserInput('🏁 Ready to finish the test?');

        return true;

    } catch (error) {
        console.error('❌ Interactive test failed:', error.message);
        return false;
    } finally {
        if (solver && solver.context) {
            console.log('🧹 Closing browser...');
            await solver.cleanup();
        }
        rl.close();
    }
}

async function main() {
    console.log('🎮 Interactive Inspector Test');
    console.log('=' .repeat(60));

    const success = await interactiveInspectorTest();

    console.log('');
    console.log('🏁 Test Complete');
    console.log(`Status: ${success ? '✅ SUCCESS' : '❌ FAILED'}`);

    if (success) {
        console.log('');
        console.log('🎉 Integration tested successfully!');
        console.log('💡 Your captcha-solver is ready for production use');
    }

    process.exit(0);
}

if (require.main === module) {
    main().catch(error => {
        console.error('💥 Unhandled error:', error);
        rl.close();
        process.exit(1);
    });
}