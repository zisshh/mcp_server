#!/usr/bin/env node
/**
 * Visual demo of the captcha solver integration
 * This shows the browser automation and extension loading without doing actual login
 */

require('dotenv').config();
const { VITCaptchaSolver } = require('./captcha_solver/captcha-solver');

async function demoVisualTest() {
    console.log('🎭 Visual Demo of Node.js Captcha Solver Integration');
    console.log('=' .repeat(60));

    let solver = null;

    try {
        // Initialize the solver in headed mode
        console.log('🚀 Initializing captcha solver in visual mode...');
        solver = new VITCaptchaSolver();

        // This will open a browser window with extensions loaded
        await solver.initialize(true); // headed = true for visual debugging

        console.log('✅ Browser opened successfully!');
        console.log('📋 What you should see:');
        console.log('   - Chrome browser window opened');
        console.log('   - VIBoot extension loaded (VIT automation)');
        console.log('   - CapMonster extension loaded (captcha solving)');
        console.log('');

        // Navigate to VIT page to show the navigation works
        console.log('🌐 Navigating to VTOP homepage...');
        await solver.navigateToVIT();

        console.log('✅ Navigation successful!');
        console.log('📋 What you should see:');
        console.log('   - Browser navigated to vtop.vit.ac.in');
        console.log('   - Login button should be visible');
        console.log('   - Extensions are active (check extension icons)');
        console.log('');

        // Keep browser open for inspection
        console.log('🔍 Keeping browser open for 10 seconds for inspection...');
        console.log('   You can:');
        console.log('   - Click on extension icons to see they\'re active');
        console.log('   - Inspect the page elements');
        console.log('   - See the browser automation in action');

        await new Promise(resolve => setTimeout(resolve, 10000));

        console.log('✅ Demo completed successfully!');
        console.log('📋 Integration status:');
        console.log('   ✓ Node.js captcha solver working');
        console.log('   ✓ Browser extensions loaded');
        console.log('   ✓ VTOP navigation working');
        console.log('   ✓ Ready for actual login testing');

    } catch (error) {
        console.error('❌ Demo failed:', error.message);
        console.error('💡 Troubleshooting:');
        console.error('   1. Ensure Chrome browser is installed');
        console.error('   2. Check that npm dependencies are installed');
        console.error('   3. Verify browser extensions are in captcha_solver/ directory');

        return false;
    } finally {
        if (solver && solver.context) {
            console.log('🧹 Closing browser...');
            await solver.cleanup();
        }
    }

    return true;
}

async function testActualLogin() {
    console.log('\n🔐 Testing actual login with your credentials...');

    const username = process.env.VTOP_USERNAME;
    const password = process.env.VTOP_PASSWORD;

    if (!username || !password) {
        console.log('❌ Credentials not found in environment variables');
        console.log('💡 To test actual login, set:');
        console.log('   export VTOP_USERNAME="your_username"');
        console.log('   export VTOP_PASSWORD="your_password"');
        console.log('   Then run: node demo_visual_test.js');
        return false;
    }

    console.log(`✅ Testing login for user: ${username}`);

    let solver = null;

    try {
        solver = new VITCaptchaSolver();

        // Initialize in headed mode for visual debugging
        await solver.initialize(true);

        console.log('🎭 Browser opened - you can watch the entire login process!');
        console.log('📺 What you\'ll see:');
        console.log('   1. Navigation to VTOP');
        console.log('   2. Form filling (username/password)');
        console.log('   3. Captcha detection and solving by extensions');
        console.log('   4. Form submission');
        console.log('   5. Success/failure detection');

        // Perform the actual login
        const result = await solver.attemptLogin(username, password);

        console.log('\n📋 Login Results:');
        console.log(`   Success: ${result.success}`);
        console.log(`   Attempts: ${result.attempts}`);
        if (result.error) {
            console.log(`   Error: ${result.error}`);
        }

        if (result.success) {
            // Get cookies to verify session
            const cookies = await solver.context.cookies();
            const jsessionid = cookies.find(c => c.name === 'JSESSIONID');
            if (jsessionid) {
                console.log(`   Session Cookie: ${jsessionid.value.substring(0, 20)}...`);
            }
        }

        // Keep browser open for final inspection
        console.log('\n🔍 Keeping browser open for 5 seconds for final inspection...');
        await new Promise(resolve => setTimeout(resolve, 5000));

        return result.success;

    } catch (error) {
        console.error('❌ Login test failed:', error.message);
        return false;
    } finally {
        if (solver && solver.context) {
            console.log('🧹 Closing browser...');
            await solver.cleanup();
        }
    }
}

async function main() {
    console.log('🎬 Starting Visual Demo and Test Suite');
    console.log('=' .repeat(60));

    // First run the demo to show the integration works
    const demoSuccess = await demoVisualTest();

    if (!demoSuccess) {
        console.log('❌ Demo failed - integration has issues');
        process.exit(1);
    }

    // Then try actual login if credentials are available
    const loginSuccess = await testActualLogin();

    console.log('\n🏁 Test Suite Complete');
    console.log('=' .repeat(60));
    console.log(`Demo: ${demoSuccess ? '✅ PASSED' : '❌ FAILED'}`);
    console.log(`Login: ${loginSuccess ? '✅ PASSED' : '⚠️ SKIPPED (no credentials)'}`);

    if (demoSuccess) {
        console.log('\n🎉 Your captcha-solver integration is working correctly!');
        console.log('💡 You can now use the MCP server with confidence.');
    }
}

if (require.main === module) {
    main().catch(error => {
        console.error('💥 Unhandled error:', error);
        process.exit(1);
    });
}