// This script runs in the background and can provide real-time detection
console.log('Python Code Detector is active');

// API endpoint URL - update this with your server's address when deployed
const API_ENDPOINT = 'http://localhost:5001/api/scan';

// Function to detect Python code and send to API for scanning
async function detectAndScanPythonCode() {
  // Look specifically for <code class="language-python"> elements
  const pythonCodeElements = [...document.querySelectorAll('code.language-python')];
  
  const result = {
    found: false,
    codeBlocks: []
  };
  
  if (pythonCodeElements.length > 0) {
    result.found = true;
    
    for (const element of pythonCodeElements) {
      const pythonCode = element.textContent || '';
      
      // Only process non-empty code blocks
      if (pythonCode.trim()) {
        result.codeBlocks.push(pythonCode);
        
        // Log that we found code
        console.log('Python code detected, sending to scanner API');
        
        try {
          console.log('Sending code to API at:', API_ENDPOINT);
          
          // First, check if the API is available
          try {
            const healthCheck = await fetch('http://localhost:5001/health', { 
              method: 'GET',
              mode: 'cors'
            });
            console.log('API health check response:', healthCheck.status);
          } catch (healthError) {
            console.error('API health check failed:', healthError);
            console.log('Make sure the API server is running at http://localhost:5001');
          }
          
          // Send the code to our API for scanning
          const response = await fetch(API_ENDPOINT, {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json'
            },
            body: JSON.stringify({ code: pythonCode }),
            mode: 'cors'
          });
          
          console.log('API response status:', response.status);
          
          if (!response.ok) {
            throw new Error(`API returned status ${response.status}`);
          }
          
          const scanResults = await response.json();
          
          // Store the latest scan results for the popup
          latestScanResults = scanResults;
          
          // Log the scan results
          console.log('Scan results from API:');
          console.log(JSON.stringify(scanResults, null, 2));
          
          // Check if the API returned a success response
          if (scanResults.success) {
            // Highlight potential issues in the UI if needed
            if (scanResults.results && scanResults.results.length > 0) {
              highlightIssues(element, scanResults.results);
            } else {
              console.log('No issues found in the scanned code');
            }
          } else {
            // Handle API error
            console.error('API error:', scanResults.error || 'Unknown error');
            console.error('Message:', scanResults.message || 'No additional message');
          }
        } catch (error) {
          console.error('Error scanning code:', error);
          console.log('Troubleshooting tips:');
          console.log('1. Make sure the API server is running (python api_server.py)');
          console.log('2. Check that the server is running on port 5001');
          console.log('3. Verify that CORS is properly configured on the server');
          console.log('4. Check browser console for network errors');
        }
      }
    }
  }
  
  return result;
}

// Function to highlight issues in the code element
function highlightIssues(codeElement, results) {
  // Create a container for the results
  const resultsDiv = document.createElement('div');
  resultsDiv.style.backgroundColor = '#f8f9fa';
  resultsDiv.style.padding = '15px';
  resultsDiv.style.marginTop = '10px';
  resultsDiv.style.border = '1px solid #ddd';
  resultsDiv.style.borderRadius = '4px';
  resultsDiv.style.fontFamily = 'monospace';
  resultsDiv.style.fontSize = '14px';
  
  // Add results header
  const headerDiv = document.createElement('div');
  headerDiv.style.backgroundColor = '#e9ecef';
  headerDiv.style.padding = '8px 12px';
  headerDiv.style.marginBottom = '10px';
  headerDiv.style.borderRadius = '4px';
  headerDiv.style.fontWeight = 'bold';
  headerDiv.textContent = 'DEPENDENCY SCAN RESULTS';
  resultsDiv.appendChild(headerDiv);
  
  // Group results by severity
  const securityIssues = [];
  const outdatedPackages = [];
  const validPackages = [];
  
  results.forEach(result => {
    if (result.typosquattingSuspicion || (result.vulnerabilities && result.vulnerabilities.count > 0)) {
      securityIssues.push(result);
    } else if (result.validOnPyPI && result.latestVersion && result.latestVersion !== 'Unknown') {
      validPackages.push(result);
    } else {
      outdatedPackages.push(result);
    }
  });
  
  // Display security issues first
  if (securityIssues.length > 0) {
    const securitySection = document.createElement('div');
    securitySection.style.marginBottom = '15px';
    
    const securityTitle = document.createElement('div');
    securityTitle.style.color = '#721c24';
    securityTitle.style.backgroundColor = '#f8d7da';
    securityTitle.style.padding = '8px 12px';
    securityTitle.style.borderRadius = '4px';
    securityTitle.style.fontWeight = 'bold';
    securityTitle.textContent = '⚠️ SECURITY CONCERNS';
    securitySection.appendChild(securityTitle);
    
    const securityList = document.createElement('ul');
    securityList.style.marginTop = '8px';
    securityList.style.paddingLeft = '20px';
    
    securityIssues.forEach(result => {
      const issueItem = document.createElement('li');
      issueItem.style.marginBottom = '8px';
      
      // Create a structured item with highlighted elements
      const packageName = document.createElement('span');
      packageName.style.fontWeight = 'bold';
      packageName.textContent = result.package;
      
      const details = document.createElement('div');
      details.style.marginLeft = '20px';
      details.style.marginTop = '5px';
      
      // Create detail rows
      let detailsHTML = '';
      
      // PyPI status
      detailsHTML += `<div>• Valid on PyPI: ${result.validOnPyPI ? '✓' : '✗'}</div>`;
      
      // Version info
      if (result.latestVersion && result.latestVersion !== 'Unknown') {
        detailsHTML += `<div>• Latest version: ${result.latestVersion}</div>`;
      }
      
      // Typosquatting warning
      if (result.typosquattingSuspicion) {
        detailsHTML += `<div style="color:#721c24;font-weight:bold;">• TYPOSQUATTING SUSPICION: Similar to ${result.typosquattingSuspicion.similarTo}</div>`;
      }
      
      // Vulnerability info
      if (result.vulnerabilities) {
        detailsHTML += `<div style="color:#721c24;font-weight:bold;">• VULNERABILITIES FOUND: ${result.vulnerabilities.count}</div>`;
      }
      
      // GitHub info
      if (result.githubInfo) {
        detailsHTML += '<div style="margin-top:5px;border-top:1px solid #ddd;padding-top:5px;">GitHub Information:</div>';
        
        if (result.githubInfo.url) {
          detailsHTML += `<div>• URL: ${result.githubInfo.url}</div>`;
        }
        
        if (result.githubInfo.stars) {
          detailsHTML += `<div>• Stars: ${result.githubInfo.stars}</div>`;
        }
        
        if (result.githubInfo.openIssues) {
          detailsHTML += `<div>• Open Issues: ${result.githubInfo.openIssues}</div>`;
        }
        
        if (result.githubInfo.creationDate) {
          detailsHTML += `<div>• Created: ${result.githubInfo.creationDate}</div>`;
        }
      }
      
      details.innerHTML = detailsHTML;
      
      issueItem.appendChild(packageName);
      issueItem.appendChild(details);
      securityList.appendChild(issueItem);
    });
    
    securitySection.appendChild(securityList);
    resultsDiv.appendChild(securitySection);
  }
  
  // Display valid packages
  if (validPackages.length > 0) {
    const validSection = document.createElement('div');
    validSection.style.marginBottom = '15px';
    
    const validTitle = document.createElement('div');
    validTitle.style.color = '#155724';
    validTitle.style.backgroundColor = '#d4edda';
    validTitle.style.padding = '8px 12px';
    validTitle.style.borderRadius = '4px';
    validTitle.style.fontWeight = 'bold';
    validTitle.textContent = '✓ VALID PACKAGES';
    validSection.appendChild(validTitle);
    
    const validList = document.createElement('ul');
    validList.style.marginTop = '8px';
    validList.style.paddingLeft = '20px';
    
    validPackages.forEach(result => {
      const packageItem = document.createElement('li');
      packageItem.style.marginBottom = '5px';
      packageItem.innerHTML = `<span style="font-weight:bold;">${result.package}</span> - Latest: ${result.latestVersion}`;
      validList.appendChild(packageItem);
    });
    
    validSection.appendChild(validList);
    resultsDiv.appendChild(validSection);
  }
  
  // Display other packages
  if (outdatedPackages.length > 0) {
    const otherSection = document.createElement('div');
    
    const otherTitle = document.createElement('div');
    otherTitle.style.color = '#383d41';
    otherTitle.style.backgroundColor = '#e2e3e5';
    otherTitle.style.padding = '8px 12px';
    otherTitle.style.borderRadius = '4px';
    otherTitle.style.fontWeight = 'bold';
    otherTitle.textContent = 'ℹ️ OTHER PACKAGES';
    otherSection.appendChild(otherTitle);
    
    const otherList = document.createElement('ul');
    otherList.style.marginTop = '8px';
    otherList.style.paddingLeft = '20px';
    
    outdatedPackages.forEach(result => {
      const packageItem = document.createElement('li');
      packageItem.style.marginBottom = '5px';
      let text = `<span style="font-weight:bold;">${result.package}</span>`;
      text += result.validOnPyPI ? ' - Valid on PyPI' : ' - Not found on PyPI';
      packageItem.innerHTML = text;
      otherList.appendChild(packageItem);
    });
    
    otherSection.appendChild(otherList);
    resultsDiv.appendChild(otherSection);
  }
  
  // No toggle button - all details are shown by default
  
  // Insert the results after the code element
  if (codeElement.parentNode) {
    codeElement.parentNode.insertBefore(resultsDiv, codeElement.nextSibling);
  }
}

// We'll only scan when explicitly triggered from the popup, so no automatic scanning
// No observer needed anymore

// Store the latest scan results
let latestScanResults = null;

// Listen for messages from popup or background script
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.action === 'scanPage') {
    detectAndScanPythonCode().then(result => {
      // Attach the latest scan results if we have them
      if (latestScanResults) {
        result.scanResults = latestScanResults;
      }
      sendResponse(result);
    });
    return true; // Indicates we'll send a response asynchronously
  }
});
