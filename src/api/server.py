#!/usr/bin/env python3
import os
import sys
import json
from flask import Flask, request, jsonify
from flask_cors import CORS
from scanner.scanner import DependencyScanner
import tempfile

app = Flask(__name__)
# Configure CORS to allow requests from Chrome extension and all origins
CORS(app, resources={r"/*": {"origins": "*", "allow_headers": ["Content-Type"], "methods": ["POST", "OPTIONS", "GET"]}})

@app.after_request
def after_request(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type')
    response.headers.add('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
    return response

@app.route('/health', methods=['GET', 'OPTIONS'])
def health_check():
    """Simple health check endpoint to verify the API is running."""
    return jsonify({
        'status': 'ok',
        'message': 'Python Code Detector API is running'
    })

@app.route('/api/scan', methods=['POST'])
def scan_code():
    """
    API endpoint to scan Python code for potential issues
    Expected JSON input: {"code": "import numpy\nimport pandas\n..."}
    """
    if not request.json or 'code' not in request.json:
        return jsonify({'error': 'No code provided'}), 400
    
    code = request.json['code']
    
    # Create a temporary directory to store the code
    with tempfile.TemporaryDirectory() as temp_dir:
        # Write the code to a temporary Python file
        temp_file_path = os.path.join(temp_dir, 'code_to_scan.py')
        with open(temp_file_path, 'w') as f:
            f.write(code)
        
        try:
            # Initialize the scanner with the temp directory
            scanner = DependencyScanner(temp_dir)
            
            # Scan the code
            scanner.find_files()  # This will find our temp file
            
            # Focus only on Python file analysis for this API
            python_files_results = {}
            for py_file in scanner.py_files:
                imports = scanner.extract_imports(py_file)
                if imports:
                    python_files_results[os.path.basename(py_file)] = imports
            
            # Format results for the extension
            formatted_results = []
            
            # Process each file's imports
            for file_name, imports in python_files_results.items():
                for package_name, info in imports.items():
                    result_item = {
                        'package': package_name,
                        'validOnPyPI': info.get('valid_on_pypi', False),
                        'latestVersion': info.get('latest_version', 'Unknown')
                    }
                    
                    # Add typosquatting info if present
                    if info.get('typosquatting_match') and info['typosquatting_match'] != 'None':
                        result_item['typosquattingSuspicion'] = {
                            'similarTo': info['typosquatting_match']
                        }
                    
                    # Add GitHub info if available
                    if info.get('github_url') and info['github_url'] != 'Not Available':
                        result_item['githubInfo'] = {
                            'url': info['github_url']
                        }
                        
                        # Add GitHub stats if available
                        if 'github_info' in info:
                            github_info = info['github_info']
                            if github_info:
                                result_item['githubInfo'].update({
                                    'stars': github_info.get('stars', 'Unknown'),
                                    'openIssues': github_info.get('open_issues', 'Unknown'),
                                    'creationDate': str(github_info.get('creation_date', 'Unknown'))
                                })
                    
                    # Add vulnerability info if available
                    if 'osv_vulnerabilities' in info and info['osv_vulnerabilities']:
                        vulnerabilities = info['osv_vulnerabilities'].get('vulns', [])
                        if vulnerabilities:
                            result_item['vulnerabilities'] = {
                                'count': len(vulnerabilities),
                                'details': vulnerabilities
                            }
                    
                    formatted_results.append(result_item)
            
            return jsonify({
                'success': True,
                'results': formatted_results
            })
            
        except Exception as e:
            print(f"API Error: {str(e)}")
            return jsonify({
                'success': False,
                'error': str(e),
                'message': 'Failed to scan the code. Check server logs for details.'
            }), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5001))
    app.run(debug=True, host='0.0.0.0', port=port)