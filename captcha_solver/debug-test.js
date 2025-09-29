require('dotenv').config();
const { VITCaptchaSolver } = require('./captcha-solver');

async function debugStepByStep() {
  console.log('🔧 Step-by-step debugging of VIT login process\n');

  const solver = new VITCaptchaSolver();

  try {
    await solver.initialize(false);

    console.log('Step 1: Navigate to VIT homepage and click login button');
    const navigated = await solver.navigateToVIT();
    console.log('Navigation result:', navigated ? '✅' : '❌');

    if (!navigated) {
      throw new Error('Navigation failed');
    }

    console.log('Current URL after navigation:', solver.page.url());

    // Pause to inspect the page
    console.log('\n⏸️ Pausing after navigation - check if we\'re on the login page');
    await solver.page.pause();

    console.log('\nStep 2: Detect CAPTCHA type');
    const captchaType = await solver.detectCaptchaType();
    console.log('CAPTCHA type:', captchaType);

    console.log('\nStep 3: Check if form fields are present');
    const usernameField = await solver.page.$('//input[@name="username"]');
    const passwordField = await solver.page.$('//input[@name="password"]');
    const submitButton = await solver.page.$('//button[text()=\'Submit\']');

    console.log('Username field found:', usernameField ? '✅' : '❌');
    console.log('Password field found:', passwordField ? '✅' : '❌');
    console.log('Submit button found:', submitButton ? '✅' : '❌');

    if (usernameField && passwordField) {
      console.log('\nStep 4: Try filling form fields');

      try {
        // Fix the clear() issue by using proper Playwright methods
        await usernameField.click({ clickCount: 3 }); // Select all
        await usernameField.fill(process.env.VIT_USERNAME);
        console.log('✅ Username filled');

        await passwordField.click({ clickCount: 3 }); // Select all
        await passwordField.fill(process.env.VIT_PASSWORD);
        console.log('✅ Password filled');

        // Pause to inspect filled form
        console.log('\n⏸️ Pausing after form filling - check if fields are filled correctly');
        await solver.page.pause();

      } catch (error) {
        console.error('❌ Form filling error:', error.message);
      }
    }

    console.log('\n🔍 Final inspection - keeping browser open');
    console.log('Press Ctrl+C to exit when done');
    await new Promise(resolve => process.on('SIGINT', resolve));

  } catch (error) {
    console.error('💥 Debug failed:', error.message);
    console.error(error.stack);
  } finally {
    await solver.cleanup();
  }
}

debugStepByStep().catch(console.error);