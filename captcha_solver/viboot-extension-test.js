require('dotenv').config();
const { chromium } = require('playwright');

async function testVibootExtensionLoading() {
  console.log('🚀 Testing viboot extension loading in Playwright...\n');

  const extensionPath = '/Users/rits/development/captcha-solver/viboot-extension/2.1.15_0';

  // Launch browser with viboot extension
  const context = await chromium.launchPersistentContext('', {
    headless: false,
    slowMo: 500,
    devtools: true,
    args: [
      `--disable-extensions-except=${extensionPath}`,
      `--load-extension=${extensionPath}`,
      '--disable-web-security',
      '--disable-features=VizDisplayCompositor'
    ]
  });

  const page = await context.newPage();

  try {
    // Add monitoring for viboot extension activity
    await page.addInitScript(() => {
      window.vibootTest = {
        fieldChanges: [],
        extensionLoaded: false,
        captchaSolved: false
      };

      // Monitor for viboot extension activity
      const originalLog = console.log;
      console.log = function(...args) {
        if (args.some(arg => typeof arg === 'string' && arg.includes('viboot'))) {
          window.vibootTest.extensionLoaded = true;
          window.vibootTest.fieldChanges.push({
            type: 'extension_log',
            message: args.join(' '),
            timestamp: Date.now()
          });
        }
        originalLog.apply(console, args);
      };

      // Monitor form field changes
      document.addEventListener('input', (e) => {
        if (e.target.name === 'username' || e.target.name === 'password' || e.target.name === 'captchaStr') {
          window.vibootTest.fieldChanges.push({
            type: 'field_filled',
            field: e.target.name,
            value: e.target.value ? '[FILLED]' : '[EMPTY]',
            timestamp: Date.now()
          });
          console.log('🔄 viboot filled field:', e.target.name, e.target.value ? '[FILLED]' : '[EMPTY]');
        }
      });

      // Monitor for CAPTCHA solving activity
      const observer = new MutationObserver((mutations) => {
        mutations.forEach((mutation) => {
          if (mutation.target.name === 'captchaStr' && mutation.target.value) {
            window.vibootTest.captchaSolved = true;
            window.vibootTest.fieldChanges.push({
              type: 'captcha_solved',
              value: mutation.target.value,
              timestamp: Date.now()
            });
            console.log('🎯 viboot solved CAPTCHA:', mutation.target.value);
          }
        });
      });

      // Start monitoring when page loads
      document.addEventListener('DOMContentLoaded', () => {
        setTimeout(() => {
          const captchaField = document.querySelector('input[name="captchaStr"]');
          if (captchaField) {
            observer.observe(captchaField, {
              attributes: true,
              attributeFilter: ['value']
            });
            console.log('👀 Monitoring CAPTCHA field for viboot activity');
          }
        }, 1000);
      });
    });

    console.log('🌐 Navigating to VIT homepage...');
    await page.goto('https://vtop.vit.ac.in');

    // Navigate to login page
    console.log('🔍 Looking for login button...');
    const loginButton = await page.waitForSelector('//button[@type=\'submit\' and contains(@class,\'btn\') and contains(@class,\'btn-primary\') and contains(@class,\'fw-bold\')]', {
      timeout: 10000
    });

    await loginButton.click();
    console.log('✅ Navigated to login page');

    // Wait for page to fully load
    await page.waitForLoadState('networkidle');
    console.log('📄 Page loaded, waiting for viboot extension to work...');

    // Monitor for 30 seconds
    for (let i = 1; i <= 15; i++) {
      await page.waitForTimeout(2000);

      const usernameValue = await page.inputValue('//input[@name="username"]').catch(() => '');
      const passwordValue = await page.inputValue('//input[@name="password"]').catch(() => '');
      const captchaValue = await page.inputValue('//input[@name="captchaStr"]').catch(() => '');

      console.log(`\n📋 Check ${i} (${i * 2}s):`);
      console.log('Username:', usernameValue || '[EMPTY]');
      console.log('Password:', passwordValue ? '[FILLED]' : '[EMPTY]');
      console.log('CAPTCHA:', captchaValue || '[EMPTY]');

      // Check if viboot has filled the fields
      if (usernameValue && passwordValue) {
        console.log('🎉 viboot has filled username and password!');

        // Check for CAPTCHA scenario
        const hasCaptchaField = await page.$('//input[@name="captchaStr"]') !== null;
        if (hasCaptchaField) {
          if (captchaValue) {
            console.log('🎯 viboot has also solved the CAPTCHA!');
            console.log('✅ viboot extension is working perfectly for Scenario 1');
            break;
          } else {
            console.log('⏳ Waiting for viboot to solve CAPTCHA...');
          }
        } else {
          console.log('📋 This is Scenario 2 (no CAPTCHA field)');
          break;
        }
      }
    }

    // Get final monitoring results
    const testResults = await page.evaluate(() => window.vibootTest || {});
    console.log('\n🔍 viboot Extension Test Results:');
    console.log('Extension loaded:', testResults.extensionLoaded);
    console.log('CAPTCHA solved:', testResults.captchaSolved);
    console.log('Field changes:', testResults.fieldChanges);

    console.log('\n🔍 Browser will stay open for manual inspection...');
    console.log('📌 Verify that viboot extension is working as expected');
    console.log('📌 Check if all fields are auto-filled');
    console.log('Press Ctrl+C to exit when done inspecting.');

    await new Promise(resolve => process.on('SIGINT', resolve));

  } catch (error) {
    console.error('❌ Test failed:', error.message);
  } finally {
    await context.close();
  }
}

testVibootExtensionLoading().catch(console.error);