#!/usr/bin/env node
/**
 * Debug version of Node.js API wrapper with Playwright inspector enabled
 */

require('dotenv').config();
const { VITCaptchaSolver } = require('./captcha-solver');

class DebugCaptchaAPI {
    constructor() {
        this.solver = null;
        this.debugMode = true; // Force debug mode
    }

    async initialize() {
        try {
            this.solver = new VITCaptchaSolver();
            // Enable headed mode and slow motion for debugging
            await this.solver.initialize(true); // headed = true

            console.error('🚀 Debug captcha solver initialized successfully');
            console.error('🎭 Browser opened in headed mode with extensions');

            return true;
        } catch (error) {
            console.error('❌ Failed to initialize debug captcha solver:', error.message);
            return false;
        }
    }

    async performLogin(username, password, baseUrl = 'https://vtop.vit.ac.in') {
        try {
            if (!this.solver) {
                const initialized = await this.initialize();
                if (!initialized) {
                    return {
                        success: false,
                        message: 'Failed to initialize debug captcha solver'
                    };
                }
            }

            console.error(`🔐 Debug login attempt for user: ${username}`);
            console.error('📺 Watch the browser window for visual debugging');

            // Perform login with captcha solving using attemptLogin method
            const loginResult = await this.solver.attemptLogin(username, password);

            if (loginResult && loginResult.success) {
                // Get cookies from the browser context
                const cookies = await this.getCookies();

                console.error(`✅ Debug login successful after ${loginResult.attempts} attempts`);

                return {
                    success: true,
                    message: `Debug login successful after ${loginResult.attempts} attempt(s)`,
                    cookies: cookies,
                    session_data: {
                        logged_in: true,
                        username: username,
                        base_url: baseUrl,
                        attempts: loginResult.attempts
                    }
                };
            } else {
                console.error(`❌ Debug login failed: ${loginResult?.error}`);
                return {
                    success: false,
                    message: loginResult?.error || 'Debug login failed after all attempts'
                };
            }

        } catch (error) {
            console.error('❌ Debug login error:', error);
            return {
                success: false,
                message: `Debug login error: ${error.message}`
            };
        }
    }

    async getCookies() {
        try {
            if (!this.solver || !this.solver.context) {
                return '';
            }

            const cookies = await this.solver.context.cookies();
            const cookieString = cookies
                .map(cookie => `${cookie.name}=${cookie.value}`)
                .join('; ');

            const jsessionCookie = cookies.find(cookie => cookie.name === 'JSESSIONID');
            if (jsessionCookie) {
                return jsessionCookie.value;
            }

            return cookieString;
        } catch (error) {
            console.error('Error getting cookies:', error);
            return '';
        }
    }

    async cleanup() {
        try {
            if (this.solver && this.solver.context) {
                console.error('🧹 Closing debug browser context in 5 seconds...');
                console.error('   You can inspect the final state now');

                // Give time to inspect the final state
                await new Promise(resolve => setTimeout(resolve, 5000));

                await this.solver.context.close();
                console.error('🧹 Debug browser context closed');
            }
        } catch (error) {
            console.error('Error during debug cleanup:', error);
        }
    }

    async processRequest(requestData) {
        try {
            const { action, username, password, base_url } = requestData;

            switch (action) {
                case 'login':
                    if (!username || !password) {
                        return {
                            success: false,
                            message: 'Username and password are required'
                        };
                    }
                    return await this.performLogin(username, password, base_url);

                case 'check':
                    return {
                        success: true,
                        message: 'Debug captcha solver is available',
                        version: '1.0.0-debug'
                    };

                default:
                    return {
                        success: false,
                        message: `Unknown action: ${action}`
                    };
            }
        } catch (error) {
            return {
                success: false,
                message: `Error processing debug request: ${error.message}`
            };
        }
    }
}

async function main() {
    const api = new DebugCaptchaAPI();

    try {
        let inputData = '';

        process.stdin.setEncoding('utf8');

        for await (const chunk of process.stdin) {
            inputData += chunk;
        }

        if (!inputData.trim()) {
            throw new Error('No input data received');
        }

        let requestData;
        try {
            requestData = JSON.parse(inputData.trim());
        } catch (error) {
            throw new Error(`Invalid JSON input: ${error.message}`);
        }

        const response = await api.processRequest(requestData);
        console.log(JSON.stringify(response));

    } catch (error) {
        const errorResponse = {
            success: false,
            message: `Debug API Error: ${error.message}`
        };
        console.log(JSON.stringify(errorResponse));
        process.exit(1);
    } finally {
        await api.cleanup();
    }
}

process.on('SIGINT', async () => {
    console.error('🛑 Received SIGINT, cleaning up debug session...');
    process.exit(0);
});

process.on('SIGTERM', async () => {
    console.error('🛑 Received SIGTERM, cleaning up debug session...');
    process.exit(0);
});

if (require.main === module) {
    main().catch(error => {
        console.error('💥 Unhandled debug error:', error);
        const errorResponse = {
            success: false,
            message: `Unhandled debug error: ${error.message}`
        };
        console.log(JSON.stringify(errorResponse));
        process.exit(1);
    });
}

module.exports = { DebugCaptchaAPI };
