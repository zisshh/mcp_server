require('dotenv').config();
const { chromium } = require('playwright');

class VITCaptchaSolver {
  constructor() {
    this.context = null;
    this.page = null;
    this.debugMode = process.env.DEBUG_MODE === 'true';
    this.maxRetries = 3;
  }

  async initialize(headless = false) {
    const path = require('path');
    const vibootExtensionPath = path.join(__dirname, 'viboot-extension', '2.1.15_0');
    const capmonsterExtensionPath = path.join(__dirname, 'capmonster-extension', '1.14.3_0');
    const userDataDir = path.join(__dirname, 'browser-profile');

    // Launch browser with both viboot and CapMonster extensions using persistent profile
    this.context = await chromium.launchPersistentContext(userDataDir, {
      headless,
      slowMo: this.debugMode ? 500 : 0,
      devtools: this.debugMode,
      args: [
        `--disable-extensions-except=${vibootExtensionPath},${capmonsterExtensionPath}`,
        `--load-extension=${vibootExtensionPath},${capmonsterExtensionPath}`,
        '--disable-web-security',
        '--disable-features=VizDisplayCompositor'
      ]
    });
    this.page = await this.context.newPage();

    // Set viewport and user agent
    await this.page.setViewportSize({ width: 1280, height: 720 });
    await this.page.setExtraHTTPHeaders({
      'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    });

    if (this.debugMode) {
      console.log('🚀 Browser initialized in debug mode');
    }
  }

  async navigateToVIT() {
    try {
      console.log('🌐 Navigating to VIT homepage...');
      await this.page.goto('https://vtop.vit.ac.in', {
        waitUntil: 'networkidle',
        timeout: 30000
      });

      // Wait for page to fully load
      await this.page.waitForLoadState('domcontentloaded');

      // Click the login button to navigate to login page
      console.log('🔍 Looking for login button...');
      const loginButton = await this.page.waitForSelector('//button[@type=\'submit\' and contains(@class,\'btn\') and contains(@class,\'btn-primary\') and contains(@class,\'fw-bold\')]', {
        timeout: 10000
      });

      if (loginButton) {
        console.log('🚀 Clicking login button...');
        await loginButton.click();

        // Wait for navigation to login page
        await this.page.waitForLoadState('networkidle');
        console.log('✅ Navigated to login page');
        return true;
      } else {
        throw new Error('Login button not found');
      }
    } catch (error) {
      console.error('❌ Navigation failed:', error.message);
      return false;
    }
  }

  async waitForVibootCaptchaSolve() {
    try {
      console.log('⏳ Waiting for viboot extension to solve CAPTCHA...');

      // Wait up to 30 seconds for viboot to solve CAPTCHA
      for (let i = 1; i <= 15; i++) {
        await this.page.waitForTimeout(2000);

        const captchaValue = await this.page.inputValue('//input[@name="captchaStr"]').catch(() => '');

        if (captchaValue && captchaValue.length > 0) {
          console.log('✅ viboot solved CAPTCHA:', captchaValue);
          return true;
        }

        console.log(`⏳ Waiting for viboot... ${i * 2}s`);
      }

      console.log('❌ viboot extension did not solve CAPTCHA within 30 seconds');
      return false;
    } catch (error) {
      console.error('❌ Error waiting for viboot CAPTCHA solve:', error.message);
      return false;
    }
  }

  async waitForCapMonsterRecaptchaSolve() {
    try {
      console.log('⏳ Waiting for CapMonster extension to solve reCAPTCHA...');

      // Wait up to 60 seconds for CapMonster extension to solve reCAPTCHA
      for (let i = 1; i <= 30; i++) {
        await this.page.waitForTimeout(2000);

        // Check if reCAPTCHA has been solved by checking the response textarea
        const recaptchaResponse = await this.page.evaluate(() => {
          const textarea = document.querySelector('textarea[name="g-recaptcha-response"]');
          return textarea ? textarea.value : '';
        }).catch(() => '');

        if (recaptchaResponse && recaptchaResponse.length > 0) {
          console.log('✅ CapMonster extension solved reCAPTCHA');
          return true;
        }

        console.log(`⏳ Waiting for CapMonster extension... ${i * 2}s`);
      }

      console.log('❌ CapMonster extension did not solve reCAPTCHA within 60 seconds');
      return false;
    } catch (error) {
      console.error('❌ Error waiting for CapMonster reCAPTCHA solve:', error.message);
      return false;
    }
  }

  async solveImageCaptcha() {
    try {
      console.log('🖼️ Solving image-based CAPTCHA...');

      // Find CAPTCHA image in captchaBlock
      const captchaBlock = await this.page.$('//div[@id="captchaBlock"]');
      if (!captchaBlock) {
        throw new Error('CAPTCHA block not found');
      }

      // Get the CAPTCHA image from captchaBlock (should be the only image there)
      const allImages = await captchaBlock.$$('img');
      if (allImages.length === 0) {
        throw new Error('No images found in captchaBlock');
      }

      // Use the first (and should be only) image in captchaBlock
      const captchaImg = allImages[0];
      console.log(`📸 Found ${allImages.length} images in captchaBlock, using the CAPTCHA image`);

      // Get image source
      const imgSrc = await captchaImg.getAttribute('src');
      console.log('📸 CAPTCHA image URL:', imgSrc.substring(0, 50) + '...');

      // For image CAPTCHAs, scrape the current page and let Scrapeless solve it
      console.log('🔧 Using current page for CAPTCHA solving...');
      const currentUrl = this.page.url();
      const result = await this.scrapelessClient.scrapeUrl(currentUrl, {
        browserOptions: {
          proxyCountry: 'ANY',
          sessionName: 'VIT_Captcha_Solve',
          sessionTTL: 600,
          solveCaptchas: true, // Enable automatic CAPTCHA solving
        }
      });

      // Extract text from the result
      let captchaText = '';
      if (result.data && result.data.text) {
        captchaText = result.data.text.replace(/[^a-zA-Z0-9]/g, '').trim();
      }

      if (!captchaText) {
        throw new Error('Failed to extract CAPTCHA text');
      }

      console.log('✅ CAPTCHA solved:', captchaText);
      return captchaText;
    } catch (error) {
      console.error('❌ Image CAPTCHA solving failed:', error.message);
      throw error;
    }
  }

  async waitForVibootCaptchaSolve() {
    try {
      console.log('⏳ Waiting for viboot extension to solve CAPTCHA...');

      // Wait up to 30 seconds for viboot to solve CAPTCHA
      for (let i = 1; i <= 15; i++) {
        await this.page.waitForTimeout(2000);

        const captchaValue = await this.page.inputValue('//input[@name="captchaStr"]').catch(() => '');

        if (captchaValue && captchaValue.length > 0) {
          console.log('✅ viboot solved CAPTCHA:', captchaValue);
          return true;
        }

        console.log(`⏳ Waiting for viboot... ${i * 2}s`);
      }

      console.log('❌ viboot extension did not solve CAPTCHA within 30 seconds');
      return false;
    } catch (error) {
      console.error('❌ Error waiting for viboot CAPTCHA solve:', error.message);
      return false;
    }
  }

  async solveRecaptcha() {
    try {
      console.log('🤖 Solving reCAPTCHA with CapMonster extension...');

      // Wait for CapMonster extension to automatically solve reCAPTCHA
      const solved = await this.waitForCapMonsterRecaptchaSolve();

      if (solved) {
        console.log('✅ CapMonster extension solved reCAPTCHA');
        return true;
      } else {
        throw new Error('CapMonster extension failed to solve reCAPTCHA');
      }
    } catch (error) {
      console.error('❌ reCAPTCHA solving failed:', error.message);
      throw error;
    }
  }

  async waitForCapMonsterRecaptchaSolve() {
    try {
      console.log('⏳ Waiting for CapMonster extension to solve reCAPTCHA...');

      // Wait up to 60 seconds for CapMonster extension to solve reCAPTCHA
      for (let i = 1; i <= 30; i++) {
        await this.page.waitForTimeout(2000);

        // Check if reCAPTCHA has been solved by checking the response textarea
        const recaptchaResponse = await this.page.evaluate(() => {
          const textarea = document.querySelector('textarea[name="g-recaptcha-response"]');
          return textarea ? textarea.value : '';
        });

        if (recaptchaResponse && recaptchaResponse.length > 0) {
          console.log('✅ CapMonster extension solved reCAPTCHA');
          return true;
        }

        // Check if reCAPTCHA iframe has been processed
        const recaptchaResolved = await this.page.evaluate(() => {
          const iframe = document.querySelector('iframe[src*="recaptcha"]');
          if (iframe) {
            // Check if the iframe shows success state
            try {
              const iframeDoc = iframe.contentDocument || iframe.contentWindow.document;
              return iframeDoc.querySelector('.recaptcha-checkbox-checked') !== null;
            } catch (e) {
              // Cross-origin iframe, can't access content
              return false;
            }
          }
          return false;
        });

        if (recaptchaResolved) {
          console.log('✅ CapMonster extension resolved reCAPTCHA checkbox');
          return true;
        }

        console.log(`⏳ Waiting for CapMonster extension... ${i * 2}s`);
      }

      console.log('❌ CapMonster extension did not solve reCAPTCHA within 60 seconds');
      return false;
    } catch (error) {
      console.error('❌ Error waiting for CapMonster reCAPTCHA solve:', error.message);
      return false;
    }
  }

  async getReCaptchaSitekey() {
    try {
      // Look for reCAPTCHA sitekey in various common locations
      const sitekey = await this.page.evaluate(() => {
        // Check iframe src
        const iframe = document.querySelector('iframe[src*="recaptcha"]');
        if (iframe) {
          const match = iframe.src.match(/k=([^&]+)/);
          if (match) return match[1];
        }

        // Check div data-sitekey
        const div = document.querySelector('[data-sitekey]');
        if (div) return div.getAttribute('data-sitekey');

        // Check script tags for grecaptcha.render
        const scripts = Array.from(document.scripts);
        for (const script of scripts) {
          const match = script.innerText.match(/sitekey['"]\s*:\s*['"]([^'"]+)/);
          if (match) return match[1];
        }

        return null;
      });

      return sitekey;
    } catch (error) {
      console.error('❌ Error getting reCAPTCHA sitekey:', error.message);
      return null;
    }
  }

  async createCapMonsterTask(websiteUrl, sitekey) {
    try {
      const response = await axios.post(`${this.capmonsterBaseUrl}/createTask`, {
        clientKey: this.capmonsterApiKey,
        task: {
          type: 'NoCaptchaTaskProxyless',
          websiteURL: websiteUrl,
          websiteKey: sitekey
        }
      });

      if (response.data.errorId !== 0) {
        throw new Error(`CapMonster error: ${response.data.errorCode}`);
      }

      return response.data.taskId;
    } catch (error) {
      console.error('❌ Error creating CapMonster task:', error.message);
      throw error;
    }
  }

  async getCapMonsterResult(taskId) {
    try {
      console.log('⏳ Waiting for CapMonster to solve reCAPTCHA...');

      // Poll for result (max 2 minutes)
      for (let i = 0; i < 60; i++) {
        await new Promise(resolve => setTimeout(resolve, 2000)); // Wait 2 seconds

        const response = await axios.post(`${this.capmonsterBaseUrl}/getTaskResult`, {
          clientKey: this.capmonsterApiKey,
          taskId: taskId
        });

        if (response.data.errorId !== 0) {
          throw new Error(`CapMonster error: ${response.data.errorCode}`);
        }

        if (response.data.status === 'ready') {
          return response.data.solution;
        }

        if (response.data.status === 'processing') {
          console.log(`⏳ Still processing... ${i * 2}s`);
          continue;
        }

        throw new Error(`Unexpected status: ${response.data.status}`);
      }

      throw new Error('CapMonster timeout - task not completed within 2 minutes');
    } catch (error) {
      console.error('❌ Error getting CapMonster result:', error.message);
      throw error;
    }
  }

  async injectReCaptchaToken(token) {
    try {
      console.log('💉 Injecting reCAPTCHA token into page...');

      await this.page.evaluate((token) => {
        // Find the reCAPTCHA callback function and call it
        if (window.grecaptcha && window.grecaptcha.getResponse) {
          // Try to find the callback function
          const callbacks = window.___grecaptcha_cfg?.clients;
          if (callbacks) {
            Object.keys(callbacks).forEach(key => {
              const client = callbacks[key];
              if (client.callback) {
                client.callback(token);
              }
            });
          }
        }

        // Also try to set the textarea value directly
        const textarea = document.querySelector('textarea[name="g-recaptcha-response"]');
        if (textarea) {
          textarea.value = token;
          textarea.style.display = '';
        }

        // Trigger any form submission events
        const forms = document.querySelectorAll('form');
        forms.forEach(form => {
          form.dispatchEvent(new Event('submit', { bubbles: true }));
        });

      }, token);

      console.log('✅ reCAPTCHA token injected successfully');
    } catch (error) {
      console.error('❌ Error injecting reCAPTCHA token:', error.message);
      throw error;
    }
  }

  async fillLoginForm(username, password, captchaText = null) {
    try {
      console.log('📝 Filling login form...');

      // Fill username using exact XPath
      const usernameField = await this.page.waitForSelector('//input[@name="username"]', { timeout: 5000 });
      if (usernameField) {
        await usernameField.click({ clickCount: 3 }); // Select all text
        await usernameField.fill(username);
        console.log('✅ Username filled');
      } else {
        throw new Error('Username field not found');
      }

      // Fill password using exact XPath
      const passwordField = await this.page.waitForSelector('//input[@name="password"]', { timeout: 5000 });
      if (passwordField) {
        await passwordField.click({ clickCount: 3 }); // Select all text
        await passwordField.fill(password);
        console.log('✅ Password filled');
      } else {
        throw new Error('Password field not found');
      }

      // Fill CAPTCHA if provided
      if (captchaText) {
        const captchaField = await this.page.waitForSelector('//input[@name="captchaStr"]', { timeout: 5000 });
        if (captchaField) {
          await captchaField.click({ clickCount: 3 }); // Select all text
          await captchaField.fill(captchaText);
          console.log('✅ CAPTCHA text filled');
        } else {
          console.log('⚠️ CAPTCHA field not found, skipping...');
        }
      }

      return true;
    } catch (error) {
      console.error('❌ Form filling failed:', error.message);
      return false;
    }
  }

  async submitLogin() {
    try {
      console.log('🚀 Submitting login form...');

      // Find and click submit button using exact XPath
      const submitBtn = await this.page.waitForSelector('//button[text()=\'Submit\']', { timeout: 5000 });
      if (submitBtn) {
        await submitBtn.click();
        console.log('✅ Submit button clicked');

        // Wait for navigation or error message
        await this.page.waitForTimeout(3000);
        return true;
      } else {
        throw new Error('Submit button not found');
      }
    } catch (error) {
      console.error('❌ Login submission failed:', error.message);
      return false;
    }
  }

  async attemptLogin(username, password) {
    let attempts = 0;

    while (attempts < this.maxRetries) {
      attempts++;
      console.log(`\n🔄 Login attempt ${attempts}/${this.maxRetries}`);

      try {
        // Navigate to login page
        const navigated = await this.navigateToVIT();
        if (!navigated) {
          throw new Error('Failed to navigate to VIT');
        }

        // Wait a bit for page to settle
        await this.page.waitForTimeout(2000);

        // Fill username and password
        console.log('📝 Filling username and password...');
        const formFilled = await this.fillLoginForm(username, password);
        if (!formFilled) {
          throw new Error('Failed to fill login form');
        }

        // Check if there's a CAPTCHA input field (Scenario 1 vs Scenario 2)
        const hasCaptchaField = await this.page.$('//input[@name="captchaStr"]') !== null;

        if (hasCaptchaField) {
          // Scenario 1: Has CAPTCHA field - wait for viboot to solve it
          console.log('🔍 Scenario 1: CAPTCHA field detected, waiting for viboot...');
          console.log('🤖 Waiting for viboot to solve image CAPTCHA...');

          const captchaSolved = await this.waitForVibootCaptchaSolve();
          if (!captchaSolved) {
            throw new Error('viboot failed to solve image CAPTCHA');
          }
        } else {
          // Scenario 2: No CAPTCHA field - submit first, then handle reCAPTCHA
          console.log('🔍 Scenario 2: No CAPTCHA field, submitting to trigger reCAPTCHA...');
        }

        // Submit the form
        console.log('🚀 Submitting form...');
        const submitted = await this.submitLogin();
        if (!submitted) {
          throw new Error('Failed to submit login form');
        }

        // If we're in Scenario 2, wait for reCAPTCHA and CapMonster to solve it
        if (!hasCaptchaField) {
          console.log('🤖 Waiting for CapMonster to solve post-submit reCAPTCHA...');
          await this.page.waitForTimeout(3000); // Wait for reCAPTCHA to appear

          const recaptchaSolved = await this.waitForCapMonsterRecaptchaSolve();
          if (!recaptchaSolved) {
            console.log('⚠️ CapMonster may not have solved reCAPTCHA, but continuing...');
          }
        }

        // Check if login was successful
        await this.page.waitForTimeout(3000);

        // Check for success indicators (you may need to adjust these selectors)
        const isLoggedIn = await this.checkLoginSuccess();

        if (isLoggedIn) {
          console.log('🎉 Login successful!');
          return { success: true, attempts };
        } else {
          console.log('❌ Login failed, retrying...');
          if (attempts >= this.maxRetries) {
            throw new Error('Max retry attempts reached');
          }
        }

      } catch (error) {
        console.error(`❌ Attempt ${attempts} failed:`, error.message);
        if (attempts >= this.maxRetries) {
          return { success: false, attempts, error: error.message };
        }
      }
    }
  }

  async checkLoginSuccess() {
    try {
      const currentUrl = this.page.url();
      console.log('🔍 Current URL after login attempt:', currentUrl);

      // Check if we're redirected away from login page
      if (!currentUrl.includes('/login')) {
        console.log('✅ Redirected away from login page - likely successful');
        return true;
      }

      // Check for error messages (login failure indicators)
      const errorIndicators = [
        'text=Invalid username',
        'text=Invalid password',
        'text=Invalid captcha',
        'text=Login failed',
        '.error',
        '.alert-danger',
        '[class*="error"]'
      ];

      for (const selector of errorIndicators) {
        const element = await this.page.$(selector);
        if (element) {
          const errorText = await element.textContent();
          console.log('❌ Found error message:', errorText);
          return false;
        }
      }

      // Check for success indicators
      const successIndicators = [
        'text=Dashboard',
        'text=Welcome',
        'text=Student',
        '[href*="logout"]',
        '.dashboard',
        '#dashboard',
        'text=Home',
        '[href*="home"]'
      ];

      for (const selector of successIndicators) {
        const element = await this.page.$(selector);
        if (element) {
          console.log('✅ Found success indicator:', selector);
          return true;
        }
      }

      // If still on login page without errors, might be successful but unclear
      console.log('⚠️ Still on login page, no clear error - checking page content...');
      const pageTitle = await this.page.title();
      console.log('📄 Page title:', pageTitle);

      // If page title changed from login, likely successful
      if (!pageTitle.toLowerCase().includes('login')) {
        console.log('✅ Page title changed from login - likely successful');
        return true;
      }

      return false;
    } catch (error) {
      console.error('❌ Error checking login success:', error.message);
      return false;
    }
  }

  async cleanup() {
    if (this.context) {
      await this.context.close();
      console.log('🧹 Browser cleaned up');
    }
  }
}

// Export for use in MCP server
module.exports = { VITCaptchaSolver };

// Main function for standalone testing
async function main() {
  const solver = new VITCaptchaSolver();

  try {
    await solver.initialize(process.env.HEADLESS !== 'true');

    const result = await solver.attemptLogin(
      process.env.VIT_USERNAME,
      process.env.VIT_PASSWORD
    );

    console.log('\n📊 Final Result:', result);

    if (result.success) {
      console.log('🎉 Login completed successfully!');
      // Keep browser open for inspection if in debug mode
      if (solver.debugMode) {
        console.log('🔍 Keeping browser open for inspection. Press Ctrl+C to exit.');
        await new Promise(resolve => process.on('SIGINT', resolve));
      }
    } else {
      console.log('❌ Login failed after all attempts');
    }

  } catch (error) {
    console.error('💥 Fatal error:', error.message);
  } finally {
    await solver.cleanup();
  }
}

// Export the class for API usage
module.exports = { VITCaptchaSolver };

// Run if called directly
if (require.main === module) {
  main().catch(console.error);
}