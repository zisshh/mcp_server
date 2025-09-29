#!/usr/bin/env node
/**
 * Test virtual display with browser extensions
 */

require('dotenv').config();
const { chromium } = require('playwright');

async function testVirtualDisplay() {
    console.log('🖥️  Testing virtual display with browser extensions...');

    let context = null;

    try {
        const path = require('path');

        // Extension paths
        const vibootExtensionPath = path.join(__dirname, 'captcha_solver', 'viboot-extension', '2.1.15_0');
        const capmonsterExtensionPath = path.join(__dirname, 'captcha_solver', 'capmonster-extension', '1.14.3_0');
        const userDataDir = path.join(__dirname, 'captcha_solver', 'browser-profile');

        console.log('🎭 Opening browser with extensions on virtual display...');

        // Launch browser with extensions (non-headless for extension compatibility)
        context = await chromium.launchPersistentContext(userDataDir, {
            headless: false, // Non-headless mode with virtual display
            slowMo: 100,
            args: [
                `--disable-extensions-except=${vibootExtensionPath},${capmonsterExtensionPath}`,
                `--load-extension=${vibootExtensionPath},${capmonsterExtensionPath}`,
                '--disable-web-security',
                '--disable-features=VizDisplayCompositor',
                '--no-sandbox',
                '--disable-dev-shm-usage',
                '--disable-gpu'
            ]
        });

        const page = await context.newPage();
        console.log('✅ Browser opened successfully on virtual display');

        // Test navigation
        console.log('🌐 Testing navigation to VTOP...');
        await page.goto('https://vtop.vit.ac.in', { timeout: 30000 });

        const title = await page.title();
        console.log(`📄 Page title: ${title}`);

        if (title.toLowerCase().includes('vtop') || title.toLowerCase().includes('vit')) {
            console.log('✅ Successfully reached VTOP homepage');
        } else {
            console.log('⚠️  Unexpected page title - check connection');
        }

        // Test clicking Student button
        console.log('🎓 Testing Student button click...');
        const studentButton = page.locator('button[type="submit"].btn.btn-primary.fw-bold');

        if (await studentButton.isVisible({ timeout: 5000 })) {
            console.log('✅ Student button found');
            await studentButton.click();
            console.log('✅ Student button clicked successfully');
        } else {
            console.log('⚠️  Student button not found');
        }

        console.log('🎉 Virtual display test completed successfully!');

        return {
            success: true,
            message: 'Virtual display working with browser extensions'
        };

    } catch (error) {
        console.error('❌ Virtual display test failed:', error.message);
        return {
            success: false,
            error: error.message
        };
    } finally {
        if (context) {
            console.log('🧹 Cleaning up...');
            await context.close();
        }
    }
}

if (require.main === module) {
    testVirtualDisplay()
        .then(result => {
            console.log('🏁 Test completed:', JSON.stringify(result, null, 2));
            process.exit(result.success ? 0 : 1);
        })
        .catch(error => {
            console.error('❌ Test failed:', error);
            process.exit(1);
        });
}

module.exports = { testVirtualDisplay };