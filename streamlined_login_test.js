#!/usr/bin/env node
/**
 * Streamlined login test that goes directly to login page and submits form
 * Fixes: unnecessary steps and missing submit button click
 */

require('dotenv').config();
const { chromium } = require('playwright');

async function streamlinedLoginTest() {
    console.log('🚀 Streamlined Login Test with Submit');
    console.log('=' .repeat(50));
    console.log('📋 This will:');
    console.log('   1. Go to VTOP homepage');
    console.log('   2. Click Student button');
    console.log('   3. Fill login form efficiently');
    console.log('   4. CLICK submit button');
    console.log('   5. Handle captcha with extensions');
    console.log('');

    let context = null;
    let page = null;

    try {
        const path = require('path');

        // Set up extension paths
        const vibootExtensionPath = path.join(__dirname, 'captcha_solver', 'viboot-extension', '2.1.15_0');
        const capmonsterExtensionPath = path.join(__dirname, 'captcha_solver', 'capmonster-extension', '1.14.3_0');
        const userDataDir = path.join(__dirname, 'captcha_solver', 'browser-profile');

        console.log('🎭 Opening browser with extensions...');

        // Launch browser with extensions
        context = await chromium.launchPersistentContext(userDataDir, {
            headless: false,
            slowMo: 500,  // Slower for visual debugging
            devtools: true,
            args: [
                `--disable-extensions-except=${vibootExtensionPath},${capmonsterExtensionPath}`,
                `--load-extension=${vibootExtensionPath},${capmonsterExtensionPath}`,
                '--disable-web-security',
                '--disable-features=VizDisplayCompositor',
                '--start-maximized'
            ]
        });

        page = await context.newPage();
        await page.setViewportSize({ width: 1280, height: 720 });
        await page.setExtraHTTPHeaders({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        });

        console.log('✅ Browser ready with extensions loaded');

        // STEP 1: Go to homepage first
        console.log('🌐 STEP 1: Going to VTOP homepage...');
        await page.goto('https://vtop.vit.ac.in', {
            waitUntil: 'networkidle',
            timeout: 30000
        });

        console.log('✅ Homepage loaded');
        console.log(`📋 Current URL: ${page.url()}`);

        // STEP 2: Click Student button to get to login page
        console.log('🎓 STEP 2: Clicking Student button...');
        const studentButton = page.locator('button[type="submit"].btn.btn-primary.fw-bold');
        await studentButton.waitFor({ state: 'visible', timeout: 10000 });
        await studentButton.click();

        // Wait for navigation to login page
        await page.waitForLoadState('networkidle');
        console.log('✅ Navigated to login page');
        console.log(`📋 Current URL: ${page.url()}`);

        // Wait for form to be ready
        await page.waitForTimeout(2000);

        // STEP 3: Fill form efficiently
        console.log('🔐 STEP 3: Filling login form...');

        const username = process.env.VTOP_USERNAME;
        const password = process.env.VTOP_PASSWORD;

        if (!username || !password) {
            throw new Error('VTOP_USERNAME and VTOP_PASSWORD environment variables required');
        }

        // Fill username
        const usernameField = page.locator('input[name="username"]');
        await usernameField.waitFor({ state: 'visible', timeout: 10000 });
        await usernameField.clear();
        await usernameField.fill(username);
        console.log(`✅ Username filled: ${username}`);

        // Fill password
        const passwordField = page.locator('input[name="password"]');
        await passwordField.waitFor({ state: 'visible', timeout: 10000 });
        await passwordField.clear();
        await passwordField.fill(password);
        console.log('✅ Password filled');

        // Check for captcha field
        let captchaFilled = false;
        try {
            const captchaField = page.locator('input[name="captchaStr"]');
            if (await captchaField.isVisible({ timeout: 3000 })) {
                console.log('🎯 Captcha field detected - waiting for extension to solve...');

                // Look for captcha image
                const captchaImg = await page.$('img[alt*="captcha" i], img[src*="captcha" i]');
                if (captchaImg) {
                    console.log('🖼️  Captcha image found');

                    // Wait a moment for extensions to process
                    await page.waitForTimeout(3000);

                    // Check if VIBoot extension filled it
                    const captchaValue = await captchaField.inputValue();
                    if (captchaValue && captchaValue.length > 0) {
                        console.log(`✅ Captcha auto-filled by extension: ${captchaValue}`);
                        captchaFilled = true;
                    } else {
                        console.log('⚠️  Captcha not auto-filled, continuing anyway...');
                    }
                }
            }
        } catch (error) {
            console.log('ℹ️  No captcha field found');
        }

        // Pause for inspection before submit
        console.log('🔍 PAUSE: Check form state before submit');
        await page.pause(); // Inspect filled form

        // STEP 4: Click submit button (THE IMPORTANT PART!)
        console.log('🚀 STEP 4: Clicking SUBMIT button...');

        // Try multiple submit button selectors (DOM-compatible)
        const submitSelectors = [
            'button[type="submit"]',
            'input[type="submit"]',
            'input[value="Execute"]',
            'input[value="Login"]',
            'input[value="Submit"]',
            'button.btn.btn-primary',
            'form button',
            'form input[type="submit"]'
        ];

        let submitClicked = false;
        for (const selector of submitSelectors) {
            try {
                const submitButton = page.locator(selector).first();
                if (await submitButton.isVisible({ timeout: 2000 })) {
                    console.log(`📍 Found submit button with selector: ${selector}`);

                    // Highlight the submit button
                    await page.evaluate((sel) => {
                        const btn = document.querySelector(sel);
                        if (btn) btn.style.border = '3px solid red';
                    }, selector);

                    await submitButton.click();
                    console.log('✅ SUBMIT BUTTON CLICKED!');
                    submitClicked = true;
                    break;
                }
            } catch (error) {
                console.log(`⚠️  Submit selector failed: ${selector}`);
            }
        }

        if (!submitClicked) {
            throw new Error('❌ Could not find or click submit button!');
        }

        // STEP 5: Wait for login response
        console.log('⏳ STEP 5: Waiting for login response...');

        // Wait for navigation or response
        await page.waitForTimeout(5000);

        const currentUrl = page.url();
        console.log(`📋 URL after submit: ${currentUrl}`);

        // Check for success/failure indicators
        if (currentUrl.includes('/login')) {
            console.log('⚠️  Still on login page - checking for errors...');

            // Check for error messages
            const errorSelectors = [
                '.alert-danger',
                '.error',
                '[class*="error"]',
                '[id*="error"]'
            ];

            let errorFound = false;
            for (const selector of errorSelectors) {
                try {
                    const errorElement = await page.$(selector);
                    if (errorElement) {
                        const errorText = await errorElement.textContent();
                        console.log(`❌ Error message: ${errorText}`);
                        errorFound = true;
                    }
                } catch (e) {
                    // Continue checking
                }
            }

            if (!errorFound) {
                console.log('ℹ️  No obvious error message found');
            }

        } else {
            console.log('🎉 LOGIN SUCCESSFUL - redirected away from login page!');

            // Try to get session cookies
            const cookies = await context.cookies();
            const jsessionId = cookies.find(c => c.name === 'JSESSIONID');
            if (jsessionId) {
                console.log(`🍪 Session cookie: ${jsessionId.value.substring(0, 20)}...`);
            }

            // STEP 6: Navigate to Digital Assignment section
            console.log('📚 STEP 6: Navigating to Digital Assignment section...');
            const assignments = await navigateToDigitalAssignments(page);

            if (assignments && assignments.length > 0) {
                console.log(`📊 Found ${assignments.length} assignments`);

                // STEP 7: Process assignments due today and create reminders
                console.log('⏰ STEP 7: Processing assignments due today...');
                await processAssignmentsDueToday(assignments);
            } else {
                console.log('⚠️  No assignments found or navigation failed');
            }
        }

        // Final pause for inspection
        console.log('🔍 FINAL PAUSE: Inspect final result');
        await page.pause(); // Inspect final state

        console.log('🏁 Assignment processing completed!');

    } catch (error) {
        console.error('❌ Test failed:', error.message);
        console.error('Stack:', error.stack);
    } finally {
        if (context) {
            console.log('🧹 Cleaning up...');
            await context.close();
        }
    }
}

if (require.main === module) {
    streamlinedLoginTest().catch(console.error);
}

async function navigateToDigitalAssignments(page) {
    console.log('🔍 Starting navigation to Digital Assignments...');

    try {
        // Step 1: Click the hamburger menu (three-lined button)
        console.log('📱 Step 1: Clicking hamburger menu...');

        // Try multiple selectors for the hamburger menu
        const hamburgerSelectors = [
            "//a[@class='navbar-brand d-inline text-dark fw-bold collapsed' and @href='#MG0001']",
            "//a[@href='#MG0001']",
            ".navbar-brand[href='#MG0001']",
            "a[href='#MG0001']",
            ".navbar-toggler",
            "[data-toggle='collapse']",
            ".navbar-brand.collapsed"
        ];

        let hamburgerMenu = null;
        for (const selector of hamburgerSelectors) {
            try {
                hamburgerMenu = page.locator(selector);
                await hamburgerMenu.waitFor({ state: 'visible', timeout: 3000 });
                console.log(`✅ Found hamburger menu with selector: ${selector}`);
                break;
            } catch (error) {
                console.log(`⚠️  Selector failed: ${selector}`);
                hamburgerMenu = null;
            }
        }

        if (!hamburgerMenu) {
            throw new Error('Could not find hamburger menu with any selector');
        }

        await hamburgerMenu.click();
        await page.waitForTimeout(2000); // Wait for menu to expand
        console.log('✅ Hamburger menu clicked');

        // Step 2: Click Digital Assignments option
        console.log('📋 Step 2: Clicking Digital Assignments...');
        const digitalAssignmentsLink = page.locator("//a[@data-url='examinations/StudentDA']");
        await digitalAssignmentsLink.waitFor({ state: 'visible', timeout: 10000 });
        await digitalAssignmentsLink.click();
        await page.waitForLoadState('networkidle');
        console.log('✅ Digital Assignments section opened');

        // Step 3: Click semester dropdown
        console.log('📅 Step 3: Selecting semester dropdown...');
        const semesterDropdown = page.locator("//select[@id='semesterSubId']");
        await semesterDropdown.waitFor({ state: 'visible', timeout: 10000 });
        await semesterDropdown.click();
        await page.waitForTimeout(1000);
        console.log('✅ Semester dropdown opened');

        // Step 4: Select Fall Semester 2025-26
        console.log('🍂 Step 4: Selecting Fall Semester 2025-26...');
        await semesterDropdown.selectOption({ label: 'Fall Semester 2025-26' });
        await page.waitForLoadState('networkidle');
        await page.waitForTimeout(3000); // Wait for assignments to load
        console.log('✅ Fall Semester 2025-26 selected');

        // Step 5: Wait for VIBoot extension to process and extract data
        console.log('🤖 Step 5: Waiting for VIBoot extension to process assignments...');
        await page.waitForTimeout(5000); // Give VIBoot time to work

        // Step 6: Extract assignment data
        console.log('📊 Step 6: Extracting assignment data...');
        const assignments = await extractAssignmentData(page);

        console.log('✅ Navigation to Digital Assignments completed');
        return assignments;

    } catch (error) {
        console.error('❌ Navigation to Digital Assignments failed:', error.message);
        return null;
    }
}

async function extractAssignmentData(page) {
    console.log('🔍 Extracting assignment data from page...');

    try {
        // Look for the specific assignments table with the 8-column structure
        const assignments = await page.evaluate(() => {
            const assignmentList = [];

            // Find tables that contain assignment data
            const tables = document.querySelectorAll('table');

            for (const table of tables) {
                const rows = table.querySelectorAll('tr');

                // Skip if no rows
                if (rows.length <= 1) continue;

                // Look for the header row with "tableheader" class or expected columns
                let headerRow = null;
                let dataStartIndex = 1;

                for (let i = 0; i < rows.length; i++) {
                    const row = rows[i];
                    const headerText = row.textContent?.toLowerCase() || '';

                    // Check if this is the assignments table header
                    if (headerText.includes('course code') &&
                        headerText.includes('course title') &&
                        headerText.includes('upcoming dues')) {
                        headerRow = row;
                        dataStartIndex = i + 1;
                        break;
                    }
                }

                if (!headerRow) continue; // Not the assignments table

                console.log('📋 Found assignments table with correct structure');

                // Extract data from each row (skip header)
                for (let i = dataStartIndex; i < rows.length; i++) {
                    const row = rows[i];
                    const cells = row.querySelectorAll('td');

                    // Should have 8 columns: Sl.No, Class Nbr, Course Code, Course Title, Upcoming Dues, Course Type, Faculty Name, Dashboard
                    if (cells.length >= 8) {
                        const upcomingDuesCell = cells[4]; // 5th column (0-indexed)
                        const upcomingDuesText = upcomingDuesCell.textContent?.trim() || '';

                        // Get VIBoot background color if applied
                        const backgroundColor = upcomingDuesCell.style.background || '';
                        let urgencyLevel = 'normal';

                        if (backgroundColor.includes('rgba(238, 75, 43')) {
                            urgencyLevel = 'urgent'; // Red background
                        } else if (backgroundColor.includes('rgba(170, 255, 0')) {
                            urgencyLevel = 'safe'; // Green background
                        }

                        const assignment = {
                            slNo: cells[0]?.textContent?.trim() || '',
                            classNbr: cells[1]?.textContent?.trim() || '',
                            courseCode: cells[2]?.textContent?.trim() || '',
                            courseTitle: cells[3]?.textContent?.trim() || '', // 4th column
                            upcomingDues: upcomingDuesText, // 5th column - VIBoot enhanced
                            courseType: cells[5]?.textContent?.trim() || '',
                            facultyName: cells[6]?.textContent?.trim() || '',
                            dashboardLink: cells[7]?.querySelector('a')?.href || '',
                            urgencyLevel: urgencyLevel, // VIBoot color classification
                            vibootBackground: backgroundColor // Raw VIBoot styling
                        };

                        // Only add if we have meaningful data
                        if (assignment.courseCode && assignment.courseTitle && assignment.upcomingDues !== '-') {
                            assignmentList.push(assignment);
                        }
                    }
                }
            }

            return assignmentList;
        });

        console.log(`📊 Extracted ${assignments.length} assignments with due dates`);

        // Log extracted assignments for debugging
        assignments.forEach((assignment, index) => {
            console.log(`${index + 1}. ${assignment.courseCode}: ${assignment.courseTitle}`);
            console.log(`   Due: ${assignment.upcomingDues} (${assignment.urgencyLevel})`);
            console.log(`   Faculty: ${assignment.facultyName}`);
            if (assignment.vibootBackground) {
                console.log(`   VIBoot Enhanced: ${assignment.vibootBackground}`);
            }
        });

        return assignments;

    } catch (error) {
        console.error('❌ Failed to extract assignment data:', error.message);
        return [];
    }
}

async function processAssignmentsDueToday(assignments) {
    console.log('⏰ Processing assignments due today...');

    try {
        // Filter assignments due today or very soon
        const todayAssignments = assignments.filter(assignment => {
            const dueDate = assignment.upcomingDues.toLowerCase();

            // Check for assignments due today or very soon
            return dueDate.includes('(1 days left)') ||  // Due tomorrow
                   dueDate.includes('(0 days left)') ||  // Due today
                   dueDate.includes('today') ||
                   assignment.urgencyLevel === 'urgent'; // VIBoot marked as urgent (red)
        });

        // Also get assignments due in next few days for context
        const soonAssignments = assignments.filter(assignment => {
            const dueDate = assignment.upcomingDues.toLowerCase();
            return dueDate.includes('(2 days left)') ||
                   dueDate.includes('(3 days left)');
        });

        console.log(`📊 Summary:`);
        console.log(`   • Due today/urgent: ${todayAssignments.length}`);
        console.log(`   • Due in 2-3 days: ${soonAssignments.length}`);
        console.log(`   • Total assignments: ${assignments.length}`);

        if (todayAssignments.length === 0) {
            console.log('✅ No urgent assignments due today');
        } else {
            console.log(`⚠️  ${todayAssignments.length} urgent assignments:`);

            todayAssignments.forEach((assignment, index) => {
                console.log(`${index + 1}. ${assignment.courseCode}: ${assignment.courseTitle}`);
                console.log(`   Due: ${assignment.upcomingDues} (${assignment.urgencyLevel})`);
                console.log(`   Faculty: ${assignment.facultyName}`);
            });
        }

        if (soonAssignments.length > 0) {
            console.log(`📅 Assignments due in next few days:`);
            soonAssignments.forEach((assignment, index) => {
                console.log(`${index + 1}. ${assignment.courseCode}: ${assignment.upcomingDues}`);
            });
        }

        // Create Apple reminders for urgent assignments
        if (todayAssignments.length > 0) {
            console.log('📱 Creating Apple reminders for urgent assignments...');
            await createAppleReminders(todayAssignments);
        }

        // Return both urgent and soon assignments
        return {
            urgent: todayAssignments,
            soon: soonAssignments,
            all: assignments
        };

    } catch (error) {
        console.error('❌ Failed to process assignments due today:', error.message);
        return { urgent: [], soon: [], all: [] };
    }
}

async function createAppleReminders(urgentAssignments) {
    console.log(`📱 Creating ${urgentAssignments.length} Apple reminders...`);

    const { spawn } = require('child_process');

    let created = 0;
    let failed = 0;

    for (const assignment of urgentAssignments) {
        try {
            // Parse due date from format "26-Sep-2025 (1 days left)" to proper date
            const dueDateMatch = assignment.upcomingDues.match(/(\d{1,2})-(\w{3})-(\d{4})/);
            let dueDate = 'tomorrow'; // default fallback

            if (dueDateMatch) {
                const [, day, month, year] = dueDateMatch;
                const monthMap = {
                    'Jan': 1, 'Feb': 2, 'Mar': 3, 'Apr': 4, 'May': 5, 'Jun': 6,
                    'Jul': 7, 'Aug': 8, 'Sep': 9, 'Oct': 10, 'Nov': 11, 'Dec': 12
                };
                const monthNum = monthMap[month];
                if (monthNum) {
                    dueDate = `date "${month} ${day}, ${year} at 11:59:00 PM"`;
                }
            }

            const title = `${assignment.courseCode}: ${assignment.courseTitle}`;
            const notes = `Due: ${assignment.upcomingDues}\\nFaculty: ${assignment.facultyName}\\nCourse Type: ${assignment.courseType}`;

            // Create AppleScript command
            const appleScript = `
                tell application "Reminders"
                    make new reminder with properties {name:"${title}", body:"${notes}", due date:${dueDate}}
                end tell
            `;

            // Execute AppleScript
            await new Promise((resolve, reject) => {
                const osascript = spawn('osascript', ['-e', appleScript]);

                let output = '';
                let error = '';

                osascript.stdout.on('data', (data) => {
                    output += data.toString();
                });

                osascript.stderr.on('data', (data) => {
                    error += data.toString();
                });

                osascript.on('close', (code) => {
                    if (code === 0) {
                        console.log(`✅ Created reminder: ${assignment.courseCode}`);
                        created++;
                        resolve();
                    } else {
                        console.log(`❌ Failed to create reminder for ${assignment.courseCode}: ${error}`);
                        failed++;
                        reject(new Error(error));
                    }
                });
            });

        } catch (error) {
            console.log(`❌ Error creating reminder for ${assignment.courseCode}:`, error.message);
            failed++;
        }
    }

    console.log(`📱 Reminder Summary: ${created} created, ${failed} failed`);

    if (created > 0) {
        console.log('✅ Check your Reminders app for new VTOP assignment reminders!');
    }

    return { created, failed };
}

module.exports = { streamlinedLoginTest };