require('dotenv').config();
const { ScrapingCrawl } = require('@scrapeless-ai/sdk');

async function testScrapelessAPI() {
  const client = new ScrapingCrawl({
    apiKey: process.env.SCRAPELESS_API_KEY,
  });

  console.log('🧪 Testing Scrapeless API...');
  console.log('API Key (first 10 chars):', process.env.SCRAPELESS_API_KEY?.substring(0, 10) + '...');

  try {
    // Test 1: Simple website scrape
    console.log('\n1️⃣ Testing simple website scrape...');
    const result1 = await client.scrapeUrl('https://httpbin.org/get', {
      browserOptions: {
        proxyCountry: 'ANY',
        sessionName: 'test',
        sessionTTL: 300,
      }
    });
    console.log('✅ Simple scrape success:', !!result1.data);

    // Test 2: VIT homepage scrape
    console.log('\n2️⃣ Testing VIT homepage scrape...');
    const result2 = await client.scrapeUrl('https://vtop.vit.ac.in', {
      browserOptions: {
        proxyCountry: 'ANY',
        sessionName: 'VIT_test',
        sessionTTL: 300,
      }
    });
    console.log('✅ VIT scrape success:', !!result2.data);

    // Test 3: CAPTCHA solving capability
    console.log('\n3️⃣ Testing CAPTCHA solving capability...');
    const result3 = await client.scrapeUrl('https://vtop.vit.ac.in', {
      browserOptions: {
        proxyCountry: 'ANY',
        sessionName: 'VIT_captcha_test',
        sessionTTL: 600,
        solveCaptchas: true,
      }
    });
    console.log('✅ CAPTCHA solving test success:', !!result3.data);

  } catch (error) {
    console.error('❌ API Test Failed:');
    console.error('Error message:', error.message);
    console.error('Error details:', error.response?.data || 'No additional details');
    console.error('Status code:', error.response?.status || 'Unknown');
  }
}

testScrapelessAPI().catch(console.error);