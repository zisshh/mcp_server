require('dotenv').config();
const { chromium } = require('playwright');

async function testVibootIntegration() {
  console.log('🚀 Testing viboot extension integration...\n');

  // Launch browser with your Chrome profile to access viboot extension
  const context = await chromium.launchPersistentContext('/Users/rits/Library/Application Support/Google/Chrome/Default', {
    headless: false,
    slowMo: 500,
    devtools: true,
    args: [
      '--disable-web-security',
      '--disable-features=VizDisplayCompositor'
    ]
  });

  const page = await context.newPage();

  try {
    // Add extension detection and monitoring
    await page.addInitScript(() => {
      window.vibootMonitor = {
        fieldChanges: [],
        extensionDetected: false
      };

      // Check if viboot extension is loaded
      setTimeout(() => {
        const extensionId = 'mhbflefepokengbccinkmfhokjkphbol';
        try {
          if (typeof chrome !== 'undefined' && chrome.runtime) {
            console.log('✅ Chrome runtime available');
            window.vibootMonitor.extensionDetected = true;
          }
        } catch (e) {
          console.log('❌ Extension detection failed:', e.message);
        }
      }, 1000);

      // Monitor form field changes
      const observer = new MutationObserver((mutations) => {
        mutations.forEach((mutation) => {
          if (mutation.type === 'attributes' && mutation.attributeName === 'value') {
            window.vibootMonitor.fieldChanges.push({
              type: 'value_change',
              element: mutation.target.name || mutation.target.id,
              value: mutation.target.value ? '[FILLED]' : '[EMPTY]',
              timestamp: Date.now()
            });
            console.log('🔄 Field auto-filled:', mutation.target.name, mutation.target.value ? '[FILLED]' : '[EMPTY]');
          }
        });
      });

      // Monitor input events (alternative to mutation observer)
      document.addEventListener('input', (e) => {
        if (e.target.name === 'username' || e.target.name === 'password' || e.target.name === 'captchaStr') {
          window.vibootMonitor.fieldChanges.push({
            type: 'input_event',
            element: e.target.name,
            value: e.target.value ? '[FILLED]' : '[EMPTY]',
            timestamp: Date.now()
          });
          console.log('📝 Input event detected:', e.target.name, e.target.value ? '[FILLED]' : '[EMPTY]');
        }
      });

      // Start monitoring after page loads
      document.addEventListener('DOMContentLoaded', () => {
        setTimeout(() => {
          const username = document.querySelector('input[name="username"]');
          const password = document.querySelector('input[name="password"]');
          const captcha = document.querySelector('input[name="captchaStr"]');

          [username, password, captcha].forEach(field => {
            if (field) {
              observer.observe(field, {
                attributes: true,
                attributeFilter: ['value'],
                childList: true,
                subtree: true
              });
              console.log('👀 Monitoring field:', field.name);
            }
          });
        }, 2000);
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
    console.log('📄 Page loaded, waiting for viboot auto-fill...');

    // Check extension status
    const extensionStatus = await page.evaluate(() => window.vibootMonitor?.extensionDetected || false);
    console.log('🔌 Extension detected:', extensionStatus ? '✅' : '❌');

    // Monitor field changes over time
    for (let i = 1; i <= 10; i++) {
      await page.waitForTimeout(2000);

      const usernameValue = await page.inputValue('//input[@name="username"]').catch(() => '');
      const passwordValue = await page.inputValue('//input[@name="password"]').catch(() => '');
      const captchaValue = await page.inputValue('//input[@name="captchaStr"]').catch(() => '');

      console.log(`\n📋 Check ${i} (${i * 2}s):`);
      console.log('Username:', usernameValue || '[EMPTY]');
      console.log('Password:', passwordValue ? '[FILLED]' : '[EMPTY]');
      console.log('CAPTCHA:', captchaValue || '[EMPTY]');

      // Check if all fields are filled
      if (usernameValue && passwordValue && (captchaValue || await page.$('//input[@name="captchaStr"]') === null)) {
        console.log('🎉 All available fields are filled by viboot!');
        break;
      }
    }

    // Get final monitoring results
    const monitoringResults = await page.evaluate(() => window.vibootMonitor || {});
    console.log('\n🔄 Detected Changes:', monitoringResults.fieldChanges);

    console.log('\n🔍 Browser will stay open for manual inspection...');
    console.log('📌 Check if viboot successfully filled the fields');
    console.log('📌 Note the timing and behavior for integration');
    console.log('Press Ctrl+C to exit when done inspecting.');

    await new Promise(resolve => process.on('SIGINT', resolve));

  } catch (error) {
    console.error('❌ Test failed:', error.message);
  } finally {
    await context.close();
  }
}

testVibootIntegration().catch(console.error);