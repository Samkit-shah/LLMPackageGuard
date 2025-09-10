document.addEventListener('DOMContentLoaded', function() {
  const scanButton = document.getElementById('scan-button');
  const statusContainer = document.getElementById('status-container');
  const codeContainer = document.getElementById('code-container');
  
  // Initial state
  statusContainer.innerHTML = `
    <div class="status">
      <strong>Python Package Security Scanner</strong>
      <p>Click "Scan Page" to detect and analyze Python code for potential security issues</p>
    </div>
  `;
  
  codeContainer.innerHTML = `
    <div class="instructions">
      <p>This tool will:</p>
      <ul>
        <li>Detect Python code on the page</li>
        <li>Analyze imported packages</li>
        <li>Check for typosquatting attacks</li>
        <li>Identify vulnerable dependencies</li>
        <li>Display results directly on the page</li>
      </ul>
    </div>
  `;
  
  // Function to trigger a scan in the active tab
  async function triggerScan() {
    // Show scanning message
    statusContainer.innerHTML = `
      <div class="status scanning">
        <strong>Scanning page for Python code...</strong>
      </div>
    `;
    codeContainer.innerHTML = '';
    
    try {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
       
      scanButton.textContent = 'Scanning...';
      scanButton.disabled = true;
      
      chrome.tabs.sendMessage(tab.id, { action: 'scanPage' }, (result) => {
        // Re-enable the button
        scanButton.textContent = 'Scan Page';
        scanButton.disabled = false;
        
        if (chrome.runtime.lastError) {
          statusContainer.innerHTML = `
            <div class="status not-found">
              <strong>Error: ${chrome.runtime.lastError.message}</strong>
            </div>
          `;
          return;
        }
        
        if (result && result.found) {
          // Check if we have scan results attached
          if (result.scanResults && result.scanResults.success) {
            const scanResults = result.scanResults;
            
            // Count issues for simple status
            let securityIssuesCount = 0;
            let totalPackagesCount = 0;
            
            if (scanResults.results && scanResults.results.length > 0) {
              totalPackagesCount = scanResults.results.length;
              
              scanResults.results.forEach(pkg => {
                if (pkg.typosquattingSuspicion || (pkg.vulnerabilities && pkg.vulnerabilities.count > 0)) {
                  securityIssuesCount++;
                }
              });
            }
            
            statusContainer.innerHTML = `
              <div class="status found">
                <strong>Scan Complete</strong> 
              </div>
            `; 
            codeContainer.innerHTML = `
              <div class="code-block">
                <p>Detailed analysis has been displayed directly on the page.</p>
                <p>Look for highlighted sections below code blocks.</p>
              </div>
            `;
            
          } else {
            // Simple detection without scan results
            statusContainer.innerHTML = `
              <div class="status found">
                <strong>Python code detected!</strong>
                <p>Found ${result.codeBlocks.length} code block(s) with class="language-python"</p>
                <p>Analysis is being performed - check the page for results.</p>
              </div>
            `;
            
            // Simple message directing to page
            codeContainer.innerHTML = `
              <div class="code-block">
                <p>Scan is processing...</p>
                <p>Results will be displayed directly on the page when complete.</p>
              </div>
            `;
          }
        } else {
          statusContainer.innerHTML = `
            <div class="status not-found">
              <strong>No Python code detected with class="language-python"</strong>
            </div>
          `;
          codeContainer.innerHTML = '';
        }
      });
    } catch (error) {
      // Re-enable the button
      scanButton.textContent = 'Scan Page';
      scanButton.disabled = false;
      
      statusContainer.innerHTML = `
        <div class="status not-found">
          <strong>Error: ${error.message}</strong>
        </div>
      `;
    }
  }
  
  // Add click event listener to the scan button
  scanButton.addEventListener('click', triggerScan);
});
  