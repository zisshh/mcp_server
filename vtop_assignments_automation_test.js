#!/usr/bin/env node
/**
 * VTOP Assignments Automation - Production Version
 * Logs into VTOP, navigates to assignments, extracts data, and creates Apple reminders
 * Designed for headless operation with Claude Desktop MCP integration
 */

require('dotenv').config();
const { chromium } = require('playwright');

async function automateVTOPAssignments() {
    console.log('🚀 VTOP Assignments Automation - Production Mode');
    console.log('=' .repeat(50));

    let context = null;
    let page = null;

    try {
        const path = require('path');

        // Set up extension paths
        const vibootExtensionPath = path.join(__dirname, 'captcha_solver', 'viboot-extension', '2.1.15_0');
        const capmonsterExtensionPath = path.join(__dirname, 'captcha_solver', 'capmonster-extension', '1.14.3_0');
        const userDataDir = path.join(__dirname, 'captcha_solver', 'browser-profile');

        console.log('🎭 Opening browser with extensions...');

        // Launch browser with extensions (headless for production)
        context = await chromium.launchPersistentContext(userDataDir, {
            headless: false, // Production mode - runs silently
            slowMo: 100,
            args: [
                `--disable-extensions-except=${vibootExtensionPath},${capmonsterExtensionPath}`,
                `--load-extension=${vibootExtensionPath},${capmonsterExtensionPath}`,
                '--disable-web-security',
                '--disable-features=VizDisplayCompositor'
            ]
        });

        page = await context.newPage();
        await page.setViewportSize({ width: 1280, height: 720 });
        await page.setExtraHTTPHeaders({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        });

        console.log('✅ Browser ready');

        // STEP 1: Go to VTOP homepage
        console.log('🌐 Navigating to VTOP homepage...');
        await page.goto('https://vtop.vit.ac.in', {
            waitUntil: 'networkidle',
            timeout: 30000
        });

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

        // Wait for VIBoot extension to solve captcha
        console.log('🎯 Waiting for VIBoot to solve captcha...');
        await page.waitForTimeout(5000);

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

        // STEP 5: Wait for login response
        console.log('⏳ Waiting for login response...');
        await page.waitForTimeout(8000);

        const currentUrl = page.url();
        if (currentUrl.includes('/login')) {
            throw new Error('Login failed - still on login page');
        }

        console.log('🎉 Login successful!');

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
        if (todayAssignments.length > 0) {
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

if (require.main === module) {
    automateVTOPAssignments()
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