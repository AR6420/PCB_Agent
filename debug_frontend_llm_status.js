/**
 * Debug script to test frontend LLM status calls exactly as the frontend does
 */

// Simulate the exact axios calls that the frontend BOMProcessor makes
const axios = require('axios');

const API_BASE_URL = 'http://localhost:3010';
const LLM_STATUS_URL = `${API_BASE_URL}/api/v1/llm/status`;
const BOM_LLM_STATUS_URL = `${API_BASE_URL}/api/v1/bom/llm-status`;

async function testFrontendLLMStatusCalls() {
  console.log('🔍 Testing Frontend LLM Status Logic...\n');
  
  // Test 1: Try the primary endpoint (/api/v1/llm/status)
  console.log('1. Testing LLM_ENDPOINTS.STATUS (/api/v1/llm/status):');
  try {
    const response = await axios.get(LLM_STATUS_URL, {
      headers: {
        'Content-Type': 'application/json',
        'Origin': 'http://localhost:3000',
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
      },
      timeout: 10000
    });
    
    console.log('✅ Primary endpoint successful!');
    console.log('Status:', response.status);
    console.log('Data preview:', JSON.stringify(response.data, null, 2).substring(0, 300) + '...');
    
    // Test the parsing logic that BOMProcessor uses
    const data = response.data;
    console.log('\n🔍 Testing BOMProcessor parsing logic:');
    
    if (data.llm_available !== undefined) {
      console.log('❌ Has llm_available field (BOM endpoint format) - this is wrong for /api/v1/llm/status');
    } else if (data.models && data.models.gpt_oss_120b) {
      console.log('✅ Has models.gpt_oss_120b field (LLM endpoint format)');
      console.log('gpt_oss_120b.available:', data.models.gpt_oss_120b.available);
      console.log('connection.available:', data.connection?.available);
      
      // This is the logic from BOMProcessor
      const available = data.success && data.connection?.available;
      const modelAvailable = data.models.gpt_oss_120b.available;
      
      console.log('Final availability calculation:');
      console.log('  data.success:', data.success);
      console.log('  data.connection?.available:', data.connection?.available);
      console.log('  Final available:', available);
      console.log('  Model available:', modelAvailable);
      
      if (available && modelAvailable) {
        console.log('✅ Should show AI Generation AVAILABLE');
      } else {
        console.log('❌ Will show AI Generation UNAVAILABLE');
        console.log('   Reason: available=' + available + ', modelAvailable=' + modelAvailable);
      }
    } else {
      console.log('❌ Unknown response format');
    }
    
  } catch (error) {
    console.log('❌ Primary endpoint failed:', error.message);
    console.log('This explains why frontend falls back to BOM endpoint');
    
    // Test 2: Try the fallback endpoint (/api/v1/bom/llm-status)
    console.log('\n2. Testing fallback BOM_ENDPOINTS.LLM_STATUS (/api/v1/bom/llm-status):');
    try {
      const response = await axios.get(BOM_LLM_STATUS_URL, {
        headers: {
          'Content-Type': 'application/json',
          'Origin': 'http://localhost:3000',
          'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
        },
        timeout: 10000
      });
      
      console.log('✅ Fallback endpoint successful!');
      console.log('Status:', response.status);
      console.log('Data preview:', JSON.stringify(response.data, null, 2).substring(0, 300) + '...');
      
      // Test the parsing logic for BOM endpoint
      const data = response.data;
      if (data.llm_available !== undefined) {
        console.log('✅ Has llm_available field (correct for BOM endpoint)');
        console.log('llm_available:', data.llm_available);
        console.log('status:', data.status);
        
        // This is the BOM endpoint parsing logic
        const available = data.success && data.llm_available && data.status === 'operational';
        
        console.log('Final availability calculation:');
        console.log('  data.success:', data.success);
        console.log('  data.llm_available:', data.llm_available);
        console.log('  data.status === "operational":', data.status === 'operational');
        console.log('  Final available:', available);
        
        if (available) {
          console.log('✅ Should show AI Generation AVAILABLE');
        } else {
          console.log('❌ Will show AI Generation UNAVAILABLE');
        }
      }
      
    } catch (fallbackError) {
      console.log('❌ Fallback endpoint also failed:', fallbackError.message);
    }
  }
  
  console.log('\n📝 Summary:');
  console.log('The frontend BOMProcessor tries LLM_ENDPOINTS.STATUS first,');
  console.log('and if that fails, falls back to BOM_ENDPOINTS.LLM_STATUS.');
  console.log('If BOTH endpoints work but parsing fails, that explains the issue.');
}

testFrontendLLMStatusCalls().catch(console.error);