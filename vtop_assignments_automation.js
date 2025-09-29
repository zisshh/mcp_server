#!/usr/bin/env node
/**
 * VTOP Assignments Automation - Production Version
 * Logs into VTOP, navigates to assignments, extracts data, and creates Apple reminders
 * Designed for headless operation with Claude Desktop MCP integration
 */

require('dotenv').config();
// Also load solver-specific env if present
try {
  const path = require('node:path');
  require('dotenv').config({ path: path.join(__dirname, 'captcha_solver', '.env') });
} catch {}
const path = require('node:path');
const fs = require('node:fs');
const { startBrowserWithExtensions, resolveExtensionPaths } = require('./src/browser/bootstrap');
const { ensureCapmonsterKey } = require('./src/browser/extensions');

// Runtime controls for MCP integration
const MODE = (process.env.AUTOMATION_MODE || 'full').toLowerCase(); // 'login' | 'fetch' | 'full'
const DISABLE_REMINDERS = String(process.env.DISABLE_REMINDERS || '').toLowerCase() === '1'
  || String(process.env.DISABLE_REMINDERS || '').toLowerCase() === 'true';

async function automateVTOPAssignments() {
    console.log('🚀 VTOP Assignments Automation - Production Mode');
    console.log('=' .repeat(50));

    let context = null;
    let page = null;

    // Set overall timeout for the entire process (1.5 minutes - conservative for Claude Desktop)
    const timeoutMs = 90000; // 1.5 minutes
    const startTime = Date.now();

    function checkTimeout() {
        if (Date.now() - startTime > timeoutMs) {
            throw new Error('Automation timeout: Process exceeded 1.5 minutes');
        }
    }

    try {
        // Resolve extension paths (prefers ./extensions/*, falls back to captcha_solver/*)
        const { vibootPath, capmonsterPath } = resolveExtensionPaths();

        // Compute persistent profile under /data when available
        const dataDir = process.env.MCP_DATA_DIR
          ? path.join(process.env.MCP_DATA_DIR, 'chrome-profile')
          : path.join(__dirname, 'captcha_solver', 'browser-profile');

        console.log('🎭 Opening browser with extensions...');
        console.log(`   • Profile: ${dataDir}`);
        console.log(`   • VIBoot: ${vibootPath}`);
        console.log(`   • CapMonster: ${capmonsterPath}`);

        try { fs.mkdirSync(dataDir, { recursive: true }); } catch {}

        // Launch with helper (headful persistent context)
        context = await startBrowserWithExtensions({ dataDir, vibootPath, capmonsterPath });
        page = await context.newPage();

        // Set very aggressive timeouts for Claude Desktop compatibility
        page.setDefaultTimeout(20000); // 20 seconds max for any operation
        page.setDefaultNavigationTimeout(30000); // 30 seconds for navigation

        await page.setViewportSize({ width: 1280, height: 720 });
        await page.setExtraHTTPHeaders({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        });

        console.log('✅ Browser ready');

        // Ensure CapMonster API key is set (persists in the profile)
        const capKey = process.env.CAPMONSTER_API_KEY || process.env.CAPMONSTER_KEY || '';
        if (capKey) {
            try {
                const res = await ensureCapmonsterKey(context, String(capKey));
                console.log(`🔑 CapMonster key ${res.updated ? 'updated' : 'ready'} (ext=${res.extId})`);
            } catch (e) {
                console.log(`⚠️  CapMonster key setup skipped: ${e?.message || e}`);
            }
        } else {
            console.log('⚠️  CAPMONSTER_API_KEY not provided; reCAPTCHA solving may fail');
        }

        // STEP 1: Go to VTOP homepage
        console.log('🌐 Navigating to VTOP homepage...');
        checkTimeout(); // Check timeout before navigation
        const baseUrl = process.env.VTOP_BASE_URL || 'https://vtop.vit.ac.in';
        await page.goto(baseUrl, {
            waitUntil: 'networkidle',
            timeout: 30000
        });

        // Save a pre-login debug snapshot
        try {
            const debugDir = process.env.MCP_DATA_DIR ? path.join(process.env.MCP_DATA_DIR, 'debug') : null;
            if (debugDir) { fs.mkdirSync(debugDir, { recursive: true }); }
            if (debugDir) {
                await page.screenshot({ path: path.join(debugDir, `pre-login-${Date.now()}.png`) });
                const html = await page.content();
                fs.writeFileSync(path.join(debugDir, `pre-login-${Date.now()}.html`), html, 'utf-8');
            }
        } catch {}

        // STEP 2: Click Student button
        console.log('🎓 Clicking Student button...');
        const studentButton = page.locator('button[type="submit"].btn.btn-primary.fw-bold');
        await studentButton.waitFor({ state: 'visible', timeout: 10000 });
        await studentButton.click();
        await page.waitForLoadState('networkidle');

        // STEP 3: Fill login form
        console.log('🔐 Filling login form...');
        const username = process.env.VTOP_USERNAME;
        const password = process.env.VTOP_PASSWORD;

        if (!username || !password) {
            throw new Error('VTOP_USERNAME and VTOP_PASSWORD environment variables required');
        }

        // Fill credentials
        const usernameField = page.locator('input[name="username"]');
        await usernameField.waitFor({ state: 'visible', timeout: 10000 });
        await usernameField.fill(username);

        const passwordField = page.locator('input[name="password"]');
        await passwordField.waitFor({ state: 'visible', timeout: 10000 });
        await passwordField.fill(password);

        // Wait for VIBoot/extension to solve captcha (poll for signal)
        const solverWait = parseInt(process.env.AUTOMATION_SOLVER_WAIT_MS || '15000', 10);
        const startWait = Date.now();
        console.log(`🎯 Waiting up to ${solverWait}ms for captcha to be solved...`);

        // Polling strategy: look for common fields that become populated or enabled
        const solved = await (async () => {
            while (Date.now() - startWait < solverWait) {
                // Check for typical captcha fields being auto-filled
                try {
                    const cap = await page.locator('input[name="captcha"]').first();
                    if (await cap.count()) {
                        const v = await cap.inputValue().catch(() => '');
                        if (v && v.length >= 4) return true;
                    }
                } catch {}

                // Check for reCAPTCHA response being present
                try {
                    const resp = await page.locator('textarea#g-recaptcha-response').first();
                    if (await resp.count()) {
                        const val = await resp.inputValue().catch(() => '');
                        if (val && val.length > 0) return true;
                    }
                } catch {}

                // Check if submit is enabled and form looks ready
                try {
                    const submitBtn = page.locator('button[type="submit"], input[type="submit"]').first();
                    if (await submitBtn.count()) {
                        const disabled = await submitBtn.isDisabled().catch(() => false);
                        if (!disabled) return true;
                    }
                } catch {}

                await page.waitForTimeout(750);
            }
            return false;
        })();
        if (!solved) console.log('⚠️  Captcha may not be fully solved yet; proceeding to submit and retry if needed.');

        // STEP 4: Submit login form
        console.log('🚀 Submitting login form...');
        const submitSelectors = [
            'button[type="submit"]',
            'input[type="submit"]',
            'input[value="Execute"]',
            'input[value="Login"]',
            'input[value="Submit"]',
            'button.btn.btn-primary',
            'form button'
        ];

        let submitClicked = false;
        for (const selector of submitSelectors) {
            try {
                const submitButton = page.locator(selector).first();
                if (await submitButton.isVisible({ timeout: 2000 })) {
                    await submitButton.click();
                    submitClicked = true;
                    break;
                }
            } catch (error) {
                continue;
            }
        }

        if (!submitClicked) {
            throw new Error('Could not find or click submit button');
        }

        // STEP 5: Wait for login response with up to 2 retries
        for (let attempt = 1; attempt <= 3; attempt++) {
            console.log(`⏳ Waiting for login response (attempt ${attempt})...`);
            await page.waitForTimeout(6000);
            const currentUrl = page.url();
            if (!currentUrl.includes('/login')) break;

            if (attempt < 3) {
                console.log('🔁 Still on login page; waiting a bit longer for captcha/validation and retrying submit...');
                await page.waitForTimeout(5000);
                try {
                    const submitButton = page.locator('button[type="submit"], input[type="submit"]').first();
                    await submitButton.click({ timeout: 2000 }).catch(() => {});
                } catch {}
            } else {
                throw new Error('Login failed - still on login page after retries');
            }
        }

        console.log('🎉 Login successful!');

        // If only login is requested, exit early with success
        if (MODE === 'login') {
            return { success: true, mode: 'login', message: 'Login successful' };
        }

        // STEP 6: Navigate to Digital Assignment section
        console.log('📚 Navigating to Digital Assignment section...');
        const assignments = await navigateToDigitalAssignments(page);

        if (assignments && assignments.length > 0) {
            console.log(`📊 Found ${assignments.length} assignments`);

            // STEP 7: Process assignments and create reminders
            console.log('⏰ Processing assignments due today...');
            const results = await processAssignmentsDueToday(assignments);

            return {
                success: true,
                totalAssignments: assignments.length,
                urgentAssignments: results.urgent.length,
                remindersCreated: results.remindersCreated || 0,
                assignments: results
            };

        } else {
            console.log('⚠️  No assignments found');
            return {
                success: true,
                totalAssignments: 0,
                urgentAssignments: 0,
                remindersCreated: 0,
                message: 'No assignments found'
            };
        }

    } catch (error) {
        console.error('❌ Automation failed:', error.message);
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

async function navigateToDigitalAssignments(page) {
    console.log('🔍 Starting navigation to Digital Assignments...');

    try {
        // Try multiple selectors for the hamburger menu
        const hamburgerSelectors = [
            "//a[@class='navbar-brand d-inline text-dark fw-bold collapsed' and @href='#MG0001']",
            "//a[@href='#MG0001']",
            ".navbar-brand[href='#MG0001']",
            "a[href='#MG0001']"
        ];

        let hamburgerMenu = null;
        for (const selector of hamburgerSelectors) {
            try {
                hamburgerMenu = page.locator(selector);
                await hamburgerMenu.waitFor({ state: 'visible', timeout: 3000 });
                break;
            } catch (error) {
                hamburgerMenu = null;
            }
        }

        if (!hamburgerMenu) {
            throw new Error('Could not find hamburger menu');
        }

        await hamburgerMenu.click();
        await page.waitForTimeout(2000);

        // Click Digital Assignments option
        const digitalAssignmentsLink = page.locator("//a[@data-url='examinations/StudentDA']");
        await digitalAssignmentsLink.waitFor({ state: 'visible', timeout: 10000 });
        await digitalAssignmentsLink.click();
        await page.waitForLoadState('networkidle');

        // Select semester dropdown
        const semesterDropdown = page.locator("//select[@id='semesterSubId']");
        await semesterDropdown.waitFor({ state: 'visible', timeout: 10000 });
        await semesterDropdown.selectOption({ label: 'Fall Semester 2025-26' });
        await page.waitForLoadState('networkidle');
        await page.waitForTimeout(5000); // Wait for VIBoot to process

        // Extract assignment data
        const assignments = await extractAssignmentData(page);
        return assignments;

    } catch (error) {
        console.error('❌ Navigation to Digital Assignments failed:', error.message);
        return null;
    }
}

async function extractAssignmentData(page) {
    try {
        const assignments = await page.evaluate(() => {
            const assignmentList = [];
            const tables = document.querySelectorAll('table');

            for (const table of tables) {
                const rows = table.querySelectorAll('tr');
                if (rows.length <= 1) continue;

                // Find assignments table
                let headerRow = null;
                let dataStartIndex = 1;

                for (let i = 0; i < rows.length; i++) {
                    const row = rows[i];
                    const headerText = row.textContent?.toLowerCase() || '';

                    if (headerText.includes('course code') &&
                        headerText.includes('course title') &&
                        headerText.includes('upcoming dues')) {
                        headerRow = row;
                        dataStartIndex = i + 1;
                        break;
                    }
                }

                if (!headerRow) continue;

                // Extract data from each row
                for (let i = dataStartIndex; i < rows.length; i++) {
                    const row = rows[i];
                    const cells = row.querySelectorAll('td');

                    if (cells.length >= 8) {
                        const upcomingDuesCell = cells[4];
                        const upcomingDuesText = upcomingDuesCell.textContent?.trim() || '';
                        const backgroundColor = upcomingDuesCell.style.background || '';

                        let urgencyLevel = 'normal';
                        if (backgroundColor.includes('rgba(238, 75, 43')) {
                            urgencyLevel = 'urgent';
                        } else if (backgroundColor.includes('rgba(170, 255, 0')) {
                            urgencyLevel = 'safe';
                        }

                        const assignment = {
                            slNo: cells[0]?.textContent?.trim() || '',
                            classNbr: cells[1]?.textContent?.trim() || '',
                            courseCode: cells[2]?.textContent?.trim() || '',
                            courseTitle: cells[3]?.textContent?.trim() || '',
                            upcomingDues: upcomingDuesText,
                            courseType: cells[5]?.textContent?.trim() || '',
                            facultyName: cells[6]?.textContent?.trim() || '',
                            dashboardLink: cells[7]?.querySelector('a')?.href || '',
                            urgencyLevel: urgencyLevel
                        };

                        if (assignment.courseCode && assignment.courseTitle && assignment.upcomingDues !== '-') {
                            assignmentList.push(assignment);
                        }
                    }
                }
            }

            return assignmentList;
        });

        console.log(`📊 Extracted ${assignments.length} assignments`);
        return assignments;

    } catch (error) {
        console.error('❌ Failed to extract assignment data:', error.message);
        return [];
    }
}

async function processAssignmentsDueToday(assignments) {
    try {
        // Filter urgent assignments
        const todayAssignments = assignments.filter(assignment => {
            const dueDate = assignment.upcomingDues.toLowerCase();
            return dueDate.includes('(1 days left)') ||
                   dueDate.includes('(0 days left)') ||
                   dueDate.includes('today') ||
                   assignment.urgencyLevel === 'urgent';
        });

        const soonAssignments = assignments.filter(assignment => {
            const dueDate = assignment.upcomingDues.toLowerCase();
            return dueDate.includes('(2 days left)') ||
                   dueDate.includes('(3 days left)');
        });

        console.log(`📊 Summary: ${todayAssignments.length} urgent, ${soonAssignments.length} soon, ${assignments.length} total`);

        // Create Apple reminders for urgent assignments
        let remindersCreated = 0;
        if (!DISABLE_REMINDERS && todayAssignments.length > 0) {
            console.log('📱 Creating Apple reminders...');
            const results = await createAppleReminders(todayAssignments);
            remindersCreated = results.created;
        }

        return {
            urgent: todayAssignments,
            soon: soonAssignments,
            all: assignments,
            remindersCreated: remindersCreated
        };

    } catch (error) {
        console.error('❌ Failed to process assignments:', error.message);
        return { urgent: [], soon: [], all: [], remindersCreated: 0 };
    }
}

async function createAppleReminders(urgentAssignments) {
    const { spawn } = require('child_process');

    let created = 0;
    let failed = 0;

    for (const assignment of urgentAssignments) {
        try {
            // Parse due date
            const dueDateMatch = assignment.upcomingDues.match(/(\d{1,2})-(\w{3})-(\d{4})/);
            let dueDate = 'tomorrow';

            if (dueDateMatch) {
                const [, day, month, year] = dueDateMatch;
                dueDate = `date "${month} ${day}, ${year} at 11:59:00 PM"`;
            }

            const title = `${assignment.courseCode}: ${assignment.courseTitle}`;
            const notes = `Due: ${assignment.upcomingDues}\\nFaculty: ${assignment.facultyName}`;

            const appleScript = `
                tell application "Reminders"
                    make new reminder with properties {name:"${title}", body:"${notes}", due date:${dueDate}}
                end tell
            `;

            await new Promise((resolve, reject) => {
                const osascript = spawn('osascript', ['-e', appleScript]);

                osascript.on('close', (code) => {
                    if (code === 0) {
                        console.log(`✅ Created reminder: ${assignment.courseCode}`);
                        created++;
                        resolve();
                    } else {
                        console.log(`❌ Failed reminder: ${assignment.courseCode}`);
                        failed++;
                        resolve(); // Don't reject, continue with other reminders
                    }
                });
            });

        } catch (error) {
            console.log(`❌ Error creating reminder for ${assignment.courseCode}`);
            failed++;
        }
    }

    console.log(`📱 Reminders: ${created} created, ${failed} failed`);
    return { created, failed };
}

async function run() {
    const MODE = (process.env.AUTOMATION_MODE || 'full').toLowerCase();
    if (MODE === 'check_extensions') {
        const { vibootPath, capmonsterPath } = resolveExtensionPaths();
        const dataDir = process.env.MCP_DATA_DIR
          ? path.join(process.env.MCP_DATA_DIR, 'chrome-profile')
          : path.join(__dirname, 'captcha_solver', 'browser-profile');

        // Force headless fallback for diagnostics when no DISPLAY or explicit HEADLESS=1
        const forceHeadless = (!process.env.DISPLAY || String(process.env.HEADLESS||'').toLowerCase() === '1');
        const ctx = await startBrowserWithExtensions({ dataDir, vibootPath, capmonsterPath, forceHeadless });

        const bgs = typeof ctx.backgroundPages === 'function' ? ctx.backgroundPages().map(p => p.url()) : [];
        let keyStatus = 'missing';
        const capKey = process.env.CAPMONSTER_API_KEY || '';
        try {
            if (capKey) {
                if (forceHeadless) {
                    // In headless diagnostics, extensions UI isn't active; record presence only
                    keyStatus = 'env-present';
                } else {
                    const res = await ensureCapmonsterKey(ctx, String(capKey));
                    keyStatus = res.updated ? 'set-now' : 'present';
                }
            }
        } catch (e) {
            // Keep informative status without failing the diagnostic
            keyStatus = capKey ? 'apply-failed' : 'missing';
        }
        await ctx.close();
        return { success: true, backgroundPages: bgs, keyStatus, headless: forceHeadless };
    }
    return automateVTOPAssignments();
}

if (require.main === module) {
    run()
      .then(result => {
        console.log('🏁 Automation completed!');
        console.log(JSON.stringify(result, null, 2));
        process.exit(0);
      })
      .catch(error => {
        console.error('❌ Automation failed:', error);
        process.exit(1);
      });
}

module.exports = { automateVTOPAssignments };
