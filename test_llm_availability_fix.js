/**
 * Test the LLM availability fix in the frontend BOMProcessor logic
 */

const axios = require('axios');

const API_BASE_URL = 'http://localhost:3010';
const LLM_STATUS_URL = `${API_BASE_URL}/api/v1/llm/status`;
const BOM_LLM_STATUS_URL = `${API_BASE_URL}/api/v1/bom/llm-status`;

async function testLLMAvailabilityLogic() {
  console.log('🔍 Testing LLM Availability Logic Fix...\n');
  
  try {
    // Test the primary endpoint
    console.log('1. Testing /api/v1/llm/status endpoint:');
    const response = await axios.get(LLM_STATUS_URL, { timeout: 10000 });
    const data = response.data;
    
    console.log('✅ API call successful');
    console.log('Response format:', Object.keys(data).join(', '));
    
    // Apply the FIXED logic from BOMProcessor line 287
    const available = data.success && data.connection?.available && data.models.gpt_oss_120b.available;
    
    console.log('\n🔧 Testing FIXED availability logic:');
    console.log('  data.success:', data.success);
    console.log('  data.connection?.available:', data.connection?.available);
    console.log('  data.models.gpt_oss_120b.available:', data.models.gpt_oss_120b.available);
    console.log('  Final result (AND of all):', available);
    
    if (available) {
      console.log('✅ FIXED LOGIC: AI Generation should show AVAILABLE');
    } else {
      console.log('❌ FIXED LOGIC: AI Generation will show UNAVAILABLE');
      console.log('   Debug individual conditions:');
      if (!data.success) console.log('   - API call failed');
      if (!data.connection?.available) console.log('   - Ollama service not connected');
      if (!data.models.gpt_oss_120b.available) console.log('   - gpt-oss:120b model not available');
    }
    
    // Also test the fallback endpoint for comparison
    console.log('\n2. Testing fallback /api/v1/bom/llm-status endpoint:');
    const bomResponse = await axios.get(BOM_LLM_STATUS_URL, { timeout: 10000 });
    const bomData = bomResponse.data;
    
    const bomAvailable = bomData.success && bomData.llm_available && bomData.status === 'operational';
    console.log('  BOM endpoint availability:', bomAvailable);
    
    // Compare results
    console.log('\n📊 Comparison:');
    console.log('  LLM endpoint result:', available);
    console.log('  BOM endpoint result:', bomAvailable);
    console.log('  Results match:', available === bomAvailable);
    
    if (available === bomAvailable) {
      console.log('✅ Both endpoints agree on availability status');
    } else {
      console.log('⚠️  Endpoints disagree - this might cause UI confusion');
    }
    
  } catch (error) {
    console.error('❌ Test failed:', error.message);
  }
}

testLLMAvailabilityLogic().catch(console.error);