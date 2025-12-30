const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

async function testConnectionWizardBOMTab() {
    console.log('🎯 Starting Connection Wizard BOM Tab Test...\n');
    
    const browser = await chromium.launch({ 
        headless: false, // Show browser for debugging
        slowMo: 1000    // Slow down for visibility
    });
    
    const context = await browser.newContext();
    const page = await context.newPage();
    
    // Enable console logging
    page.on('console', msg => {
        console.log(`[BROWSER CONSOLE ${msg.type().toUpperCase()}]:`, msg.text());
    });
    
    // Enable error logging
    page.on('pageerror', error => {
        console.error(`[PAGE ERROR]:`, error);
    });
    
    try {
        console.log('📋 Connection Wizard BOM Tab Test Report\n' + '='.repeat(60));
        
        // Step 1: Navigate to the application
        console.log('\n1️⃣ STEP 1: Navigate to http://localhost:3000');
        await page.goto('http://localhost:3000');
        await page.waitForLoadState('networkidle');
        
        // Take initial screenshot
        await page.screenshot({ path: 'bom_test_step1_homepage.png', fullPage: true });
        console.log('   ✅ Successfully navigated to http://localhost:3000');
        console.log('   📸 Screenshot saved: bom_test_step1_homepage.png');
        
        // Step 2: Navigate to BOM tab
        console.log('\n2️⃣ STEP 2: Navigate to BOM processing tab');
        
        // Look for the BOM navigation tab/button
        const bomTabSelectors = [
            'button:has-text("BOM")',
            'a:has-text("BOM")',
            'button[data-testid="bom-tab"]',
            '[role="tab"]:has-text("BOM")',
            '.nav button:has-text("BOM")',
            'nav button:has-text("BOM")'
        ];
        
        let bomTabButton = null;
        let bomTabSelector = null;
        
        for (const selector of bomTabSelectors) {
            try {
                bomTabButton = await page.locator(selector).first();
                if (await bomTabButton.count() > 0 && await bomTabButton.isVisible()) {
                    bomTabSelector = selector;
                    console.log(`   ✅ Found BOM tab: ${selector}`);
                    break;
                }
            } catch (e) {
                // Continue searching
            }
        }
        
        if (bomTabButton && await bomTabButton.count() > 0) {
            await bomTabButton.click();
            console.log('   ✅ Clicked BOM tab');
            await page.waitForTimeout(2000); // Wait for tab switch
            await page.screenshot({ path: 'bom_test_step2_bom_tab.png', fullPage: true });
            console.log('   📸 Screenshot saved: bom_test_step2_bom_tab.png');
        } else {
            console.log('   ❌ BOM tab not found - checking if we are already on BOM page');
            await page.screenshot({ path: 'bom_test_step2_no_bom_tab.png', fullPage: true });
        }
        
        // Step 3: Upload a sample BOM file
        console.log('\n3️⃣ STEP 3: Upload sample BOM file');
        
        const sampleBomPath = path.resolve('/Users/aswnthraja/PCB_Agent.v2 copy/backend/test_data/simple_bom.csv');
        
        // Look for file input
        const fileInput = await page.locator('input[type="file"]').first();
        if (await fileInput.count() > 0) {
            await fileInput.setInputFiles(sampleBomPath);
            console.log('   ✅ BOM file uploaded successfully');
            await page.waitForTimeout(3000); // Wait for file processing
            await page.screenshot({ path: 'bom_test_step3_file_uploaded.png', fullPage: true });
            console.log('   📸 Screenshot saved: bom_test_step3_file_uploaded.png');
        } else {
            console.log('   ❌ File input not found');
            await page.screenshot({ path: 'bom_test_step3_no_file_input.png', fullPage: true });
        }
        
        // Step 4: Look for Processing Mode section
        console.log('\n4️⃣ STEP 4: Locate Processing Mode section');
        
        const processingModeSelectors = [
            'h3:has-text("Processing Mode")',
            '[class*="processing-mode"]',
            'div:has-text("Processing Mode")',
            'div:has-text("Auto Generation")',
            'div:has-text("Connection Wizard")'
        ];
        
        let processingModeSection = null;
        let processingModeSelector = null;
        
        for (const selector of processingModeSelectors) {
            try {
                processingModeSection = await page.locator(selector).first();
                if (await processingModeSection.count() > 0 && await processingModeSection.isVisible()) {
                    processingModeSelector = selector;
                    console.log(`   ✅ Found Processing Mode section: ${selector}`);
                    break;
                }
            } catch (e) {
                // Continue searching
            }
        }
        
        if (!processingModeSection || await processingModeSection.count() === 0) {
            console.log('   ⚠️ Processing Mode section not immediately visible - scrolling down');
            await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight * 0.3));
            await page.waitForTimeout(1000);
            
            // Try again after scrolling
            for (const selector of processingModeSelectors) {
                try {
                    processingModeSection = await page.locator(selector).first();
                    if (await processingModeSection.count() > 0 && await processingModeSection.isVisible()) {
                        processingModeSelector = selector;
                        console.log(`   ✅ Found Processing Mode section after scrolling: ${selector}`);
                        break;
                    }
                } catch (e) {
                    // Continue searching
                }
            }
        }
        
        await page.screenshot({ path: 'bom_test_step4_processing_mode_search.png', fullPage: true });
        console.log('   📸 Screenshot saved: bom_test_step4_processing_mode_search.png');
        
        // Step 5: Look for "Switch Mode" button
        console.log('\n5️⃣ STEP 5: Look for "Switch Mode" button');
        
        const switchModeSelectors = [
            'button:has-text("Switch Mode")',
            'button:has-text("Mode")',
            'button[data-testid="switch-mode"]',
            '.mode-switch',
            'button[title*="switch"]',
            'button[title*="mode"]',
            'a:has-text("Switch Mode")'
        ];
        
        let switchModeButton = null;
        let switchModeSelector = null;
        
        for (const selector of switchModeSelectors) {
            try {
                switchModeButton = await page.locator(selector).first();
                if (await switchModeButton.count() > 0 && await switchModeButton.isVisible()) {
                    switchModeSelector = selector;
                    console.log(`   ✅ Found Switch Mode button: ${selector}`);
                    break;
                }
            } catch (e) {
                // Continue searching
            }
        }
        
        if (switchModeButton && await switchModeButton.count() > 0) {
            try {
                await switchModeButton.click();
                console.log('   ✅ Clicked Switch Mode button');
                await page.waitForTimeout(2000);
                await page.screenshot({ path: 'bom_test_step5_switch_mode_clicked.png', fullPage: true });
                console.log('   📸 Screenshot saved: bom_test_step5_switch_mode_clicked.png');
            } catch (error) {
                console.log(`   ❌ Error clicking Switch Mode button: ${error.message}`);
            }
        } else {
            console.log('   ❌ Switch Mode button not found');
            await page.screenshot({ path: 'bom_test_step5_no_switch_mode.png', fullPage: true });
        }
        
        // Step 6: Look for Connection Wizard mode selection
        console.log('\n6️⃣ STEP 6: Look for Connection Wizard mode option');
        
        const wizardModeSelectors = [
            'button:has-text("Connection Wizard")',
            'button:has-text("Wizard")',
            '[data-mode="wizard"]',
            '[value="wizard"]',
            'input[type="radio"]:near(:text("Wizard"))',
            'label:has-text("Connection Wizard")',
            'div:has-text("Connection Wizard")',
            // More specific selectors based on the component code
            'button[data-testid="wizard-mode"]',
            '.wizard-mode',
            '[class*="wizard"]'
        ];
        
        let wizardModeElement = null;
        let wizardModeSelector = null;
        
        for (const selector of wizardModeSelectors) {
            try {
                wizardModeElement = await page.locator(selector).first();
                if (await wizardModeElement.count() > 0 && await wizardModeElement.isVisible()) {
                    wizardModeSelector = selector;
                    console.log(`   ✅ Found Connection Wizard option: ${selector}`);
                    break;
                }
            } catch (e) {
                // Continue searching
            }
        }
        
        if (wizardModeElement && await wizardModeElement.count() > 0) {
            try {
                await wizardModeElement.click();
                console.log('   ✅ Selected Connection Wizard mode');
                await page.waitForTimeout(2000);
                await page.screenshot({ path: 'bom_test_step6_wizard_selected.png', fullPage: true });
                console.log('   📸 Screenshot saved: bom_test_step6_wizard_selected.png');
            } catch (error) {
                console.log(`   ❌ Error selecting Connection Wizard mode: ${error.message}`);
            }
        } else {
            console.log('   ❌ Connection Wizard mode option not found');
            
            // Let's look for any buttons or clickable elements with wizard-related text
            console.log('   🔍 Searching for any wizard-related UI elements...');
            try {
                const allElements = await page.locator('*').all();
                const wizardElements = [];
                
                for (let i = 0; i < Math.min(allElements.length, 100); i++) {
                    try {
                        const text = await allElements[i].textContent();
                        if (text && (text.toLowerCase().includes('wizard') || text.toLowerCase().includes('connection'))) {
                            const tagName = await allElements[i].evaluate(el => el.tagName);
                            wizardElements.push(`${tagName}: "${text}"`);
                        }
                    } catch (e) {
                        // Skip elements that can't be accessed
                    }
                }
                
                if (wizardElements.length > 0) {
                    console.log('   📋 Found wizard-related elements:');
                    wizardElements.forEach(el => console.log(`     • ${el}`));
                } else {
                    console.log('   📋 No wizard-related elements found in visible text');
                }
            } catch (e) {
                console.log('   ⚠️ Could not search for wizard elements:', e.message);
            }
            
            await page.screenshot({ path: 'bom_test_step6_no_wizard_option.png', fullPage: true });
        }
        
        // Step 7: Look for any mode indicators
        console.log('\n7️⃣ STEP 7: Check for current mode indicators');
        
        const modeIndicatorSelectors = [
            '.mode-indicator',
            '[class*="mode"]',
            '[data-mode]',
            '.active',
            '.selected',
            '.current',
            'span:has-text("Auto Generation")',
            'span:has-text("Connection Wizard")',
            'div:has-text("Processing Mode")'
        ];
        
        let foundModeIndicators = [];
        
        for (const selector of modeIndicatorSelectors) {
            try {
                const elements = await page.locator(selector).all();
                for (const element of elements) {
                    if (await element.isVisible()) {
                        const text = await element.textContent();
                        if (text && text.trim().length > 0) {
                            foundModeIndicators.push(`${selector}: "${text.trim()}"`);
                        }
                    }
                }
            } catch (e) {
                // Continue searching
            }
        }
        
        if (foundModeIndicators.length > 0) {
            console.log('   ✅ Found mode indicators:');
            foundModeIndicators.forEach(indicator => console.log(`     • ${indicator}`));
        } else {
            console.log('   ❌ No mode indicators found');
        }
        
        await page.screenshot({ path: 'bom_test_step7_mode_indicators.png', fullPage: true });
        console.log('   📸 Screenshot saved: bom_test_step7_mode_indicators.png');
        
        // Step 8: Look for "Start S-Expression Generation" button
        console.log('\n8️⃣ STEP 8: Look for generation start button');
        
        const startButtonSelectors = [
            'button:has-text("Start S-Expression Generation")',
            'button:has-text("Start Generation")',
            'button:has-text("Generate")',
            'button:has-text("Process")',
            'button:has-text("Start")',
            'button:has-text("Convert")',
            'button[type="submit"]',
            '.start-button',
            '.generate-button',
            'button[data-testid="start-generation"]'
        ];
        
        let startButton = null;
        let startButtonSelector = null;
        
        for (const selector of startButtonSelectors) {
            try {
                startButton = await page.locator(selector).first();
                if (await startButton.count() > 0 && await startButton.isVisible()) {
                    startButtonSelector = selector;
                    console.log(`   ✅ Found Start button: ${selector}`);
                    break;
                }
            } catch (e) {
                // Continue searching
            }
        }
        
        if (startButton && await startButton.count() > 0) {
            try {
                const isEnabled = await startButton.isEnabled();
                const buttonText = await startButton.textContent();
                console.log(`   📋 Button text: "${buttonText}"`);
                console.log(`   📋 Button enabled: ${isEnabled}`);
                
                if (isEnabled) {
                    await startButton.click();
                    console.log('   ✅ Clicked Start button');
                    await page.waitForTimeout(3000); // Wait for response
                    await page.screenshot({ path: 'bom_test_step8_start_clicked.png', fullPage: true });
                    console.log('   📸 Screenshot saved: bom_test_step8_start_clicked.png');
                } else {
                    console.log('   ⚠️ Start button found but disabled');
                    await page.screenshot({ path: 'bom_test_step8_start_disabled.png', fullPage: true });
                }
            } catch (error) {
                console.log(`   ❌ Error clicking Start button: ${error.message}`);
            }
        } else {
            console.log('   ❌ Start button not found');
            await page.screenshot({ path: 'bom_test_step8_no_start_button.png', fullPage: true });
        }
        
        // Step 9: Monitor for wizard interface
        console.log('\n9️⃣ STEP 9: Monitor for wizard interface activation');
        
        await page.waitForTimeout(3000); // Wait for any processing
        
        const wizardInterfaceSelectors = [
            '.wizard',
            '.connection-wizard',
            '[data-wizard="true"]',
            '[class*="wizard"]',
            'h2:has-text("Connection Wizard")',
            'div:has-text("Step")',
            '.step-indicator',
            '.wizard-step',
            '.wizard-container'
        ];
        
        let wizardInterfaceFound = false;
        let wizardElements = [];
        
        for (const selector of wizardInterfaceSelectors) {
            try {
                const elements = await page.locator(selector).all();
                for (const element of elements) {
                    if (await element.isVisible()) {
                        const text = await element.textContent();
                        wizardElements.push(`${selector}: "${text?.substring(0, 50)}..."`);
                        wizardInterfaceFound = true;
                    }
                }
            } catch (e) {
                // Continue searching
            }
        }
        
        if (wizardInterfaceFound) {
            console.log('   ✅ Wizard interface detected:');
            wizardElements.forEach(element => console.log(`     • ${element}`));
        } else {
            console.log('   ❌ No wizard interface detected');
        }
        
        await page.screenshot({ path: 'bom_test_step9_wizard_interface.png', fullPage: true });
        console.log('   📸 Screenshot saved: bom_test_step9_wizard_interface.png');
        
        // Step 10: Check current URL and page state
        console.log('\n🔟 STEP 10: Final page state analysis');
        
        const currentUrl = page.url();
        console.log(`   📍 Current URL: ${currentUrl}`);
        
        const pageTitle = await page.title();
        console.log(`   📄 Page title: "${pageTitle}"`);
        
        // Get any visible headings to understand page state
        const headings = await page.locator('h1, h2, h3').all();
        const visibleHeadings = [];
        
        for (const heading of headings) {
            if (await heading.isVisible()) {
                const text = await heading.textContent();
                if (text && text.trim().length > 0) {
                    visibleHeadings.push(text.trim());
                }
            }
        }
        
        if (visibleHeadings.length > 0) {
            console.log('   📋 Visible headings on page:');
            visibleHeadings.forEach(heading => console.log(`     • "${heading}"`));
        }
        
        await page.screenshot({ path: 'bom_test_step10_final_state.png', fullPage: true });
        console.log('   📸 Final screenshot saved: bom_test_step10_final_state.png');
        
        // Summary
        console.log('\n📊 CONNECTION WIZARD BOM TAB TEST SUMMARY');
        console.log('='.repeat(60));
        console.log(`✅ Navigation to frontend successful`);
        console.log(`${bomTabButton && await bomTabButton.count() > 0 ? '✅' : '❌'} BOM tab navigation`);
        console.log(`${await page.locator('input[type="file"]').count() > 0 ? '✅' : '❌'} File upload functionality`);
        console.log(`${processingModeSection && await processingModeSection.count() > 0 ? '✅' : '❌'} Processing Mode section found`);
        console.log(`${switchModeButton && await switchModeButton.count() > 0 ? '✅' : '❌'} Switch Mode button found`);
        console.log(`${wizardModeElement && await wizardModeElement.count() > 0 ? '✅' : '❌'} Connection Wizard option found`);
        console.log(`${startButton && await startButton.count() > 0 ? '✅' : '❌'} Start Generation button found`);
        console.log(`${wizardInterfaceFound ? '✅' : '❌'} Wizard interface activation detected`);
        
        // Key Findings
        console.log('\n🔍 KEY FINDINGS:');
        if (!bomTabButton || await bomTabButton.count() === 0) {
            console.log('   • BOM tab navigation may not be working properly');
        }
        if (!processingModeSection || await processingModeSection.count() === 0) {
            console.log('   • Processing Mode section not visible - may require file upload first');
        }
        if (!switchModeButton || await switchModeButton.count() === 0) {
            console.log('   • Switch Mode button not found - may be conditionally displayed');
        }
        if (!wizardModeElement || await wizardModeElement.count() === 0) {
            console.log('   • Connection Wizard mode option not accessible');
        }
        if (!wizardInterfaceFound) {
            console.log('   • Wizard interface did not activate - mode switch may not be working');
        }
        
        console.log('\n📁 Generated Screenshots:');
        console.log('   • bom_test_step1_homepage.png - Initial homepage');
        console.log('   • bom_test_step2_bom_tab.png - After BOM tab click');
        console.log('   • bom_test_step3_file_uploaded.png - After file upload');
        console.log('   • bom_test_step4_processing_mode_search.png - Processing mode search');
        console.log('   • bom_test_step5_switch_mode_clicked.png - After switch mode click');
        console.log('   • bom_test_step6_wizard_selected.png - After wizard selection');
        console.log('   • bom_test_step7_mode_indicators.png - Mode indicators check');
        console.log('   • bom_test_step8_start_clicked.png - After start button click');
        console.log('   • bom_test_step9_wizard_interface.png - Wizard interface check');
        console.log('   • bom_test_step10_final_state.png - Final state');
        
    } catch (error) {
        console.error('❌ Test failed with error:', error);
        await page.screenshot({ path: 'bom_test_error_state.png', fullPage: true });
        console.log('📸 Error screenshot saved: bom_test_error_state.png');
    } finally {
        await browser.close();
        console.log('\n🏁 BOM Tab Test completed!');
    }
}

// Run the test
testConnectionWizardBOMTab().catch(console.error);