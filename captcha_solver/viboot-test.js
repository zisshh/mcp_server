require('dotenv').config();
const { chromium } = require('playwright');

async function testVibootBehavior() {
  console.log('🧪 Testing viboot extension behavior...\n');

  // Note: This will test without extension first to see normal behavior
  const browser = await chromium.launch({
    headless: false,
    slowMo: 1000,
    devtools: true
  });

  const page = await browser.newPage();

  try {
    // Add DOM change monitoring
    await page.addInitScript(() => {
      // Monitor form field changes
      window.fieldChanges = [];

      const observer = new MutationObserver((mutations) => {
        mutations.forEach((mutation) => {
          if (mutation.type === 'attributes' && mutation.attributeName === 'value') {
            window.fieldChanges.push({
              type: 'value_change',
              element: mutation.target.name || mutation.target.id,
              timestamp: Date.now()
            });
            console.log('Field value changed:', mutation.target.name, mutation.target.value);
          }
        });
      });

      // Start monitoring after page loads
      document.addEventListener('DOMContentLoaded', () => {
        setTimeout(() => {
          const username = document.querySelector('input[name="username"]');
          const password = document.querySelector('input[name="password"]');
          const captcha = document.querySelector('input[name="captchaStr"]');

          [username, password, captcha].forEach(field => {
            if (field) {
              observer.observe(field, { attributes: true, attributeFilter: ['value'] });
              console.log('👀 Watching field:', field.name);
            }
          });
        }, 1000);
      });
    });

    console.log('🌐 Navigating to VIT login page...');
    await page.goto('https://vtop.vit.ac.in');

    // Click login button to get to login page
    console.log('🔍 Looking for login button...');
    const loginButton = await page.waitForSelector('//button[@type=\'submit\' and contains(@class,\'btn\') and contains(@class,\'btn-primary\') and contains(@class,\'fw-bold\')]', {
      timeout: 10000
    });

    await loginButton.click();
    console.log('✅ Navigated to login page');

    // Wait for page to fully load
    await page.waitForLoadState('networkidle');
    console.log('📄 Page loaded, waiting for potential auto-fill...');

    // Check initial field values
    await page.waitForTimeout(2000);

    const usernameValue = await page.inputValue('//input[@name="username"]').catch(() => '');
    const passwordValue = await page.inputValue('//input[@name="password"]').catch(() => '');
    const captchaValue = await page.inputValue('//input[@name="captchaStr"]').catch(() => '');

    console.log('\n📋 Initial Field Values:');
    console.log('Username:', usernameValue || '[EMPTY]');
    console.log('Password:', passwordValue ? '[FILLED]' : '[EMPTY]');
    console.log('CAPTCHA:', captchaValue || '[EMPTY]');

    // Wait longer and check again
    console.log('\n⏳ Waiting 10 seconds for potential auto-fill...');
    await page.waitForTimeout(10000);

    const usernameValue2 = await page.inputValue('//input[@name="username"]').catch(() => '');
    const passwordValue2 = await page.inputValue('//input[@name="password"]').catch(() => '');
    const captchaValue2 = await page.inputValue('//input[@name="captchaStr"]').catch(() => '');

    console.log('\n📋 Field Values After 10 seconds:');
    console.log('Username:', usernameValue2 || '[EMPTY]');
    console.log('Password:', passwordValue2 ? '[FILLED]' : '[EMPTY]');
    console.log('CAPTCHA:', captchaValue2 || '[EMPTY]');

    // Check for DOM changes
    const fieldChanges = await page.evaluate(() => window.fieldChanges || []);
    console.log('\n🔄 Detected Field Changes:', fieldChanges);

    console.log('\n🔍 Browser will stay open for manual inspection...');
    console.log('📌 Check if viboot extension filled the fields automatically');
    console.log('📌 In the console, run: document.querySelector(\'input[name="username"]\').value');
    console.log('Press Ctrl+C to exit when done inspecting.');

    await new Promise(resolve => process.on('SIGINT', resolve));

  } catch (error) {
    console.error('❌ Test failed:', error.message);
  } finally {
    await browser.close();
  }
}

testVibootBehavior().catch(console.error);