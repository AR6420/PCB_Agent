// Quick fix for Connection Wizard mode switching
// Run this in the browser console or add as a bookmarklet

(function() {
    console.log('🔧 Applying Connection Wizard mode fix...');
    
    // Force wizard mode in localStorage
    localStorage.setItem('bom-processing-mode', 'wizard');
    console.log('✅ Set processing mode to wizard');
    
    // Create a visible debug button for easy wizard activation
    const debugButton = document.createElement('button');
    debugButton.innerHTML = '🧙 Force Wizard Mode';
    debugButton.style.cssText = `
        position: fixed;
        top: 10px;
        right: 10px;
        z-index: 9999;
        background: #8B5CF6;
        color: white;
        border: none;
        padding: 10px 15px;
        border-radius: 6px;
        font-weight: bold;
        cursor: pointer;
        box-shadow: 0 2px 10px rgba(0,0,0,0.2);
    `;
    
    debugButton.onclick = function() {
        localStorage.setItem('bom-processing-mode', 'wizard');
        console.log('🧙 Wizard mode activated!');
        alert('Wizard mode activated! Refresh the page and go to BOM section.');
        location.reload();
    };
    
    // Add the button to the page
    document.body.appendChild(debugButton);
    
    // Also trigger a page refresh to apply wizard mode
    console.log('🔄 Refreshing page to apply wizard mode...');
    setTimeout(() => location.reload(), 1000);
    
})();