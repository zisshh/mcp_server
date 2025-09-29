#!/usr/bin/env node
/**
 * Node.js API wrapper for VIT Captcha Solver
 * Communicates with Python via stdin/stdout JSON protocol
 */

require('dotenv').config();
const { VITCaptchaSolver } = require('./captcha-solver');

class CaptchaAPI {
    constructor() {
        this.solver = null;
        this.debugMode = process.env.DEBUG_MODE === 'true';
    }

    /**
     * Initialize the captcha solver
     */
    async initialize() {
        try {
            this.solver = new VITCaptchaSolver();
            await this.solver.initialize(false); // Always headless for API

            if (this.debugMode) {
                console.error('🚀 Captcha solver initialized successfully');
            }

            return true;
        } catch (error) {
            console.error('❌ Failed to initialize captcha solver:', error.message);
            return false;
        }
    }

    /**
     * Perform login to VTOP
     */
    async performLogin(username, password, baseUrl = 'https://vtop.vit.ac.in') {
        try {
            if (!this.solver) {
                const initialized = await this.initialize();
                if (!initialized) {
                    return {
                        success: false,
                        message: 'Failed to initialize captcha solver'
                    };
                }
            }

            if (this.debugMode) {
                console.error(`🔐 Attempting login for user: ${username}`);
            }

            // Perform login with captcha solving using attemptLogin method
            const loginResult = await this.solver.attemptLogin(username, password);

            if (loginResult && loginResult.success) {
                // Get cookies from the browser context
                const cookies = await this.getCookies();

                return {
                    success: true,
                    message: `Login successful after ${loginResult.attempts} attempt(s)`,
                    cookies: cookies,
                    session_data: {
                        logged_in: true,
                        username: username,
                        base_url: baseUrl,
                        attempts: loginResult.attempts
                    }
                };
            } else {
                return {
                    success: false,
                    message: loginResult?.error || 'Login failed after all attempts'
                };
            }

        } catch (error) {
            console.error('❌ Login error:', error);
            return {
                success: false,
                message: `Login error: ${error.message}`
            };
        }
    }

    /**
     * Get cookies from the current browser session
     */
    async getCookies() {
        try {
            if (!this.solver || !this.solver.context) {
                return '';
            }

            const cookies = await this.solver.context.cookies();

            // Convert cookies to cookie string format
            const cookieString = cookies
                .map(cookie => `${cookie.name}=${cookie.value}`)
                .join('; ');

            // Extract JSESSIONID specifically for VTOP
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

    /**
     * Cleanup resources
     */
    async cleanup() {
        try {
            if (this.solver && this.solver.context) {
                await this.solver.context.close();
                if (this.debugMode) {
                    console.error('🧹 Browser context closed');
                }
            }
        } catch (error) {
            console.error('Error during cleanup:', error);
        }
    }

    /**
     * Process a single request
     */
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
                        message: 'Captcha solver is available',
                        version: '1.0.0'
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
                message: `Error processing request: ${error.message}`
            };
        }
    }
}

/**
 * Main execution function
 */
async function main() {
    const api = new CaptchaAPI();

    try {
        // Read input from stdin
        let inputData = '';

        // Handle stdin data
        process.stdin.setEncoding('utf8');

        for await (const chunk of process.stdin) {
            inputData += chunk;
        }

        if (!inputData.trim()) {
            throw new Error('No input data received');
        }

        // Parse JSON request
        let requestData;
        try {
            requestData = JSON.parse(inputData.trim());
        } catch (error) {
            throw new Error(`Invalid JSON input: ${error.message}`);
        }

        // Process the request
        const response = await api.processRequest(requestData);

        // Send response to stdout
        console.log(JSON.stringify(response));

    } catch (error) {
        // Send error response
        const errorResponse = {
            success: false,
            message: `API Error: ${error.message}`
        };
        console.log(JSON.stringify(errorResponse));
        process.exit(1);
    } finally {
        // Cleanup
        await api.cleanup();
    }
}

// Handle process termination
process.on('SIGINT', async () => {
    console.error('🛑 Received SIGINT, cleaning up...');
    process.exit(0);
});

process.on('SIGTERM', async () => {
    console.error('🛑 Received SIGTERM, cleaning up...');
    process.exit(0);
});

// Run the main function
if (require.main === module) {
    main().catch(error => {
        console.error('💥 Unhandled error:', error);
        const errorResponse = {
            success: false,
            message: `Unhandled error: ${error.message}`
        };
        console.log(JSON.stringify(errorResponse));
        process.exit(1);
    });
}

module.exports = { CaptchaAPI };