require('dotenv').config();
const { VITCaptchaSolver } = require('./captcha-solver');

async function runWithInspector() {
  console.log('🔍 Starting CAPTCHA solver with Playwright Inspector');
  console.log('💡 The browser will open in debug mode for visual inspection');
  console.log('📱 Use Playwright Inspector to step through the process\n');

  const solver = new VITCaptchaSolver();

  try {
    // Initialize with headless=false for visual debugging
    await solver.initialize(false);

    // Pause for inspector to attach
    console.log('⏸️  Pausing for Playwright Inspector...');
    console.log('🌐 Navigate to: https://playwright.dev/docs/debug#playwright-inspector');
    console.log('🔗 Or run: npx playwright codegen https://vtop.vit.ac.in\n');

    // Add a pause point for debugging
    await solver.page.pause();

    // Start the login process
    const result = await solver.attemptLogin(
      process.env.VIT_USERNAME,
      process.env.VIT_PASSWORD
    );

    console.log('\n📊 Test Result:', result);

    if (result.success) {
      console.log('✅ CAPTCHA solving and login successful!');
      console.log('🎉 You can now integrate this into your MCP server');
    } else {
      console.log('❌ Login failed. Check the logs above for details.');
    }

    // Keep browser open for further inspection
    console.log('\n🔍 Keeping browser open for inspection...');
    console.log('Press Ctrl+C to exit when done inspecting.');
    await new Promise(resolve => process.on('SIGINT', resolve));

  } catch (error) {
    console.error('💥 Test failed:', error.message);
    console.error(error.stack);
  } finally {
    await solver.cleanup();
  }
}

// Function to test individual components
async function testComponents() {
  console.log('🧪 Testing individual components...\n');

  const solver = new VITCaptchaSolver();

  try {
    await solver.initialize(false);

    // Test navigation
    console.log('1️⃣ Testing navigation...');
    const navigated = await solver.navigateToVIT();
    console.log('Navigation result:', navigated ? '✅' : '❌');

    if (navigated) {
      // Test CAPTCHA detection
      console.log('\n2️⃣ Testing CAPTCHA detection...');
      await solver.page.waitForTimeout(2000);
      const captchaType = await solver.detectCaptchaType();
      console.log('CAPTCHA type detected:', captchaType);

      // Pause for manual inspection
      await solver.page.pause();
    }

  } catch (error) {
    console.error('💥 Component test failed:', error.message);
  } finally {
    await solver.cleanup();
  }
}

// Main execution
async function main() {
  const args = process.argv.slice(2);

  if (args.includes('--components')) {
    await testComponents();
  } else {
    await runWithInspector();
  }
}

if (require.main === module) {
  main().catch(console.error);
}