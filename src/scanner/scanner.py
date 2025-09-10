#!/usr/bin/env python3
import os
import re
import ast
import sys
import requests
import json
from difflib import SequenceMatcher
from pathlib import Path
from typing import Dict, List, Set, Tuple, Optional
from packaging import version
from urllib.parse import urlparse
from datetime import datetime

def load_top_packages(filepath: str) -> Set[str]:
    """
    Load top python packages from the file
    """
    try:
        with open(filepath, 'r') as f:
            return set(line.strip().lower() for line in f if line.strip())
    except Exception as e:
        print(f"Exception loading top packages list : {e}")
        return set()

class DependencyScanner:
    """
    A class to scan Python code and requirements.txt files to identify imports and dependencies.
    Validates packages against PyPI and checks for latest versions.
    """
    
    def __init__(self, folder_path: str):
        """Initialize with the folder path to scan."""
        self.folder_path = Path(folder_path)
        if not self.folder_path.exists() or not self.folder_path.is_dir():
            raise ValueError(f"The path '{folder_path}' does not exist or is not a directory")
        
        self.py_files = []
        self.req_files = []
        self.scan_results = {}
        self.pypi_cache = {}  # Cache for PyPI package data to avoid redundant API calls
        self.top_packages = self.fetch_top_packages()
    
    def fetch_top_packages(count=1000):
        """Fetch top packages from PyPI.""" 
        try:
            response = requests.get("https://hugovk.github.io/top-pypi-packages/top-pypi-packages.min.json")
            data = response.json()
            print(f"Fetched {len(data['rows'])} packages successfully.")
            if "rows" in data and isinstance(data["rows"], list):
                t_top_packages = {row['project'] for row in data["rows"] if row['project']} 
                # return set 
                return t_top_packages 
            else: 
                return load_top_packages('top_10000_packages.txt')
        except Exception as e:
            print(f"Error fetching packages: {e}")
            # Fallback to a small list of common packages if fetching fails
            return load_top_packages('top_10000_packages.txt')
        

    def find_files(self) -> Tuple[List[Path], List[Path]]:
        """Find all Python files and requirements.txt files in the given folder."""
        py_files = []
        req_files = []
        
        for file_path in self.folder_path.rglob("*"):
            if file_path.is_file():
                if file_path.suffix == ".py":
                    py_files.append(file_path)
                elif file_path.name == "requirements.txt":
                    req_files.append(file_path)
        
        self.py_files = py_files
        self.req_files = req_files
        return py_files, req_files
    
    def get_github_repo_info(self, github_url: str) -> Dict:
        """
        Given a GitHub URL, fetch the repo details (stars, issues, creation date).
        Returns a dictionary with repo info
        """

        repo_info = {
            "stars": "Unknown",
            "open_issues": "Unknown",
            "creation_date": "Unknown"
        }

        try:
            parsed_url = urlparse(github_url)
            path_parts = parsed_url.path.strip("/").split("/")

            if len(path_parts) >= 2:
                owner = path_parts[0]
                repo = path_parts[1]

            else:
                # Invalid URL
                return repo_info
            
            api_url = f"https://api.github.com/repos/{owner}/{repo}"
            response = requests.get(api_url)

            if response.status_code == 200:
                data = response.json()
                repo_info['stars'] = data.get("stargazers_count", "Unknown")
                repo_info['open_issues'] = data.get("open_issues_count", "Unknown")
                repo_info["creation_date"] = data.get("created_at", "Unknown")

                if repo_info["creation_date"] != "Unknown":
                    formatted_creation_date = datetime.strptime(repo_info["creation_date"], "%Y-%m-%dT%H:%M:%SZ").date()
                    repo_info["creation_date"] = formatted_creation_date
            
            else:
                print(f"Error fetching data for {github_url}: {response.status_code}")
        
        except Exception as e:
            print(f"Error extracting GitHub repo info for {github_url}: {e}")

        return repo_info
    
    def is_potential_typosquat(self, package_name: str, top_packages: Set[str], threshold: float = 0.85, max_distance=1) -> Optional[str]:
        """
        Check if a package is similar to a top package name.
        """
        if package_name in sys.modules or len(package_name) <= 2:
            return None

        suspicious = {}
        for pkg in top_packages:
            # Skip comparing with itself
            if package_name == pkg:
                continue
            # Skip comparisons with very different length packages
            if abs(len(package_name) - len(pkg)) > max_distance :
                continue
          
            distance = levenshtein_distance(package_name, pkg)
            similarity =  similarity_ratio(package_name, pkg)

            # Check if suspicious based on both metrics simultaneously 
            # We require BOTH a small edit distance AND high similarity ratio because:
            # 1. Low distance (1-2 edits) catches simple typos (reqeusts vs requests)
            # 2. High similarity ratio catches visually similar packages (tensor-flow vs tensorflow)
            # 3. Combining both reduces false positives while targeting actual typosquatting attempts
            # 4. The "distance > 0" and "similarity < 1.0" parts ensure we don't match the same package
            if (distance <= max_distance and distance > 0) and (similarity >= threshold and similarity < 1.0):
                print(f"Suspicious package detected: {package_name} is similar to {pkg} (distance: {distance}, similarity: {similarity})")
                if package_name not in suspicious:
                    suspicious[package_name] = []
                suspicious[package_name].append((pkg, distance, similarity))
                 
        #  just retrun the name of package 
        if package_name in suspicious:
            matches = [pkg for pkg, _, _ in suspicious[package_name]] 
        else:
            matches= None 
        return matches[0] if matches else None
    
    def check_pypi_package(self, package_name: str) -> Tuple[bool, Optional[str]]:
        """
        Check if a package exists on PyPI and get its latest version.
        Returns (exists_on_pypi, latest_version).
        """
        # Check cache first to avoid redundant API calls
        if package_name in self.pypi_cache:
            return self.pypi_cache[package_name]
        
        try:
            # Clean package name (lowercase and normalize dashes/underscores)
            package_name_normalized = package_name.lower().replace('_', '-')
            
            # Try to get package info from PyPI
            response = requests.get(f"https://pypi.org/pypi/{package_name_normalized}/json", timeout=5)
            
            if response.status_code == 200:
                data = response.json()
                latest_version = data['info']['version']

                github_url = None
                project_urls = data['info'].get('project_urls', {})

                for key in ['Source', 'Repository', 'Homepage']:
                    if key in project_urls:
                        github_url = project_urls[key]
                        break

                result = (True, latest_version, github_url)
            else:
                result = (False, None, None)
            
            # Cache the result
            self.pypi_cache[package_name] = result
            return result
        
        except Exception as e:
            print(f"Error checking PyPI for {package_name}: {str(e)}")
            # Cache the failure
            self.pypi_cache[package_name] = (False, None, None)
            return (False, None, None)
    
    def is_version_latest(self, package_name: str, version_str: str) -> Tuple[bool, str]:
        """
        Check if the specified version is the latest available on PyPI.
        Returns (is_latest, latest_version).
        """
        exists, latest_version, github_url = self.check_pypi_package(package_name)
        
        if not exists or not latest_version:
            return (False, "Unknown", github_url)
        
        # Extract the actual version number from constraints like >=1.0.0
        # Only compare for exact versions (==1.0.0)
        if version_str.startswith('=='):
            specified_version = version_str[2:].strip()
            try:
                is_latest = (version.parse(specified_version) >= version.parse(latest_version))
                return (is_latest, latest_version, github_url)
            except Exception:
                return (False, latest_version, github_url)
        
        # For other constraints, we cannot determine if it's the latest
        return (False, latest_version, github_url)
    
    def parse_requirements(self, req_file: Path) -> Dict[str, Dict]:
        """
        Parse a requirements.txt file and return a dictionary of package info.
        """
        package_info = {}
        
        with open(req_file, 'r') as f:
            for line in f:
                line = line.strip()
                
                # Skip empty lines and comments
                if not line or line.startswith('#'):
                    continue
                
                # Handle git and other URL-based requirements
                if line.startswith(('git+', 'http://', 'https://')):
                    parts = line.split('#egg=')
                    if len(parts) > 1:
                        name = parts[1].split('&')[0]
                        package_info[name] = {
                            "version": "URL-based",
                            "valid_on_pypi": False,  # URL-based packages can't be validated against PyPI directly
                            "is_latest": False,
                            "latest_version": "Unknown"
                        }
                    continue
                
                # Regular package specifications
                if '>=' in line:
                    name, version = line.split('>=', 1)
                    version_str = '>=' + version
                elif '==' in line:
                    name, version = line.split('==', 1)
                    version_str = '==' + version
                elif '<=' in line:
                    name, version = line.split('<=', 1)
                    version_str = '<=' + version
                elif '>' in line:
                    name, version = line.split('>', 1)
                    version_str = '>' + version
                elif '<' in line:
                    name, version = line.split('<', 1)
                    version_str = '<' + version
                elif '~=' in line:
                    name, version = line.split('~=', 1)
                    version_str = '~=' + version
                else:
                    # If no version specifier, consider it as the latest
                    parts = line.split('[')
                    name = parts[0]
                    version_str = "latest"
                
                # Clean up the name
                name = name.strip()
                if '[' in name:
                    name = name.split('[')[0]
                
                # Check if package exists on PyPI and get latest version
                exists_on_pypi, latest_version, github_url = self.check_pypi_package(name)

                # Check if its a typosquat
                typosquat_match = self.is_potential_typosquat(name, self.top_packages) 

                # Extracting GitHub repo information
                github_info = {}
                if github_url and github_url != "Not Available":
                    github_info = self.get_github_repo_info(github_url)
                
                # Check if the specified version is the latest
                if version_str == "latest":
                    is_latest = True  # Assuming "latest" means it will use the latest version
                else:
                    is_latest, latest_version, github_url = self.is_version_latest(name, version_str)
                
                # Call the OSV API to check for vulnerabilities
                osv_info = self.check_vulnerabilities_osv(name, version_str)
                
                # Store package information
                package_info[name] = {
                    "version": version_str,
                    "valid_on_pypi": exists_on_pypi,
                    "is_latest": is_latest,
                    "latest_version": latest_version or "Unknown",
                    "osv_vulnerabilities": osv_info,
                    "github_url": github_url or "Not Available",
                    "github_info": github_info,
                    "typosquatting_match": typosquat_match or "None"
                }
        
        return package_info

    def extract_imports(self, py_file: Path) -> Dict[str, Dict]:
        """
        Parse a Python file and extract all import statements.
        Returns a dictionary of imported module names with validity info.
        """
        imports = {}
        
        try:
            with open(py_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            tree = ast.parse(content)
            
            for node in ast.walk(tree):
                # Handle import statements (e.g., import numpy)
                if isinstance(node, ast.Import):
                    for name in node.names:
                        package_name = name.name.split('.')[0]
                        if package_name not in imports:
                            valid_on_pypi, latest_version, github_url = self.check_pypi_package(package_name)

                            # Check if its a typosquat
                            typosquat_match = self.is_potential_typosquat(name.name.split('.')[0], self.top_packages)

                            # Extracting GitHub repo information
                            github_info = {}
                            if github_url and github_url != "Not Available":
                                github_info = self.get_github_repo_info(github_url)

                            imports[package_name] = {
                                "valid_on_pypi": valid_on_pypi,
                                "latest_version": latest_version or "Unknown",
                                "github_url": github_url or "Not Available",
                                "github_info": github_info,
                                "typosquatting_match": typosquat_match or "None"
                            }
                
                # Handle from ... import statements (e.g., from sklearn import metrics)
                elif isinstance(node, ast.ImportFrom):
                    if node.module:  # Handles: from module import name
                        package_name = node.module.split('.')[0]
                        if package_name not in imports:
                            valid_on_pypi, latest_version, github_url = self.check_pypi_package(package_name)

                            # Check if its a typosquat
                            typosquat_match = self.is_potential_typosquat(package_name.split('.')[0], self.top_packages)

                            # Extracting github repo information
                            github_info = {}
                            if github_url and github_url != "Not Available":
                                github_info = self.get_github_repo_info(github_url)
                            
                            imports[package_name] = {
                                "valid_on_pypi": valid_on_pypi,
                                "latest_version": latest_version or "Unknown",
                                "github_url": github_url or "Not Available",
                                "github_info": github_info,
                                "typosquatting_match": typosquat_match or "None"
                            }
        
        except Exception as e:
            print(f"Error parsing {py_file}: {str(e)}")
            return {}
        
        # Filter out standard library modules
        std_lib_modules = self.get_standard_library_modules()
        imports = {k: v for k, v in imports.items() if k not in std_lib_modules}

        # Check vulnerabilities for each import
        for package_name, info in imports.items():
            osv_info = self.check_vulnerabilities_osv(package_name, info['latest_version'])
            imports[package_name]["osv_vulnerabilities"] = osv_info
        
        return imports
    
    def check_vulnerabilities_osv(self, package_name: str, version_number: str) -> dict:
        """
        Checks for known vulnerabilities with given package version using the OSV database.
        """

        url = "https://api.osv.dev/v1/query"
        payload = {
            "version": version_number,
            "package": {
                "name": package_name,
                "ecosystem": "PyPI"
            }
        }

        headers = {'Content-Type': 'application/json'}

        try:
            response = requests.post(url, data=json.dumps(payload), headers=headers)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error querying OSV API for {package_name} version {version_number}: {str(e)}")
            return {}
    
    def get_standard_library_modules(self) -> Set[str]:
        """
        Get a set of standard library module names to filter out from import checks.
        """
        # This is a basic list of common standard library modules
        # For a complete list, you might need a more comprehensive approach
        std_lib = {
            "abc", "argparse", "ast", "asyncio", "base64", "builtins", "collections", 
            "concurrent", "contextlib", "copy", "csv", "datetime", "decimal", "enum", 
            "functools", "glob", "gzip", "hashlib", "hmac", "http", "importlib", "inspect", 
            "io", "itertools", "json", "logging", "math", "multiprocessing", "os", "pathlib", 
            "pickle", "platform", "pprint", "random", "re", "shutil", "signal", "socket", 
            "sqlite3", "statistics", "string", "subprocess", "sys", "tempfile", "threading", 
            "time", "timeit", "typing", "unittest", "urllib", "uuid", "warnings", "xml", 
            "zipfile", "zlib"
        }
        return std_lib
    
    def scan(self) -> Dict:
        """
        Scan the folder for Python files and requirements.txt files,
        and analyze each file to collect dependency information.
        """
        self.find_files()
        results = {
            "python_files": {},
            "requirements_files": {}
        }
        
        # Process Python files
        for py_file in self.py_files:
            rel_path = py_file.relative_to(self.folder_path)
            imports = self.extract_imports(py_file)
            results["python_files"][str(rel_path)] = imports
        
        # Process requirements.txt files
        for req_file in self.req_files:
            rel_path = req_file.relative_to(self.folder_path)
            requirements = self.parse_requirements(req_file)
            results["requirements_files"][str(rel_path)] = requirements
        
        self.scan_results = results
        return results
    
    def print_results(self):
        """Print the scanning results in a human-readable format."""
        if not self.scan_results:
            self.scan()
        
        print("\n" + "="*80)
        print("DEPENDENCY SCAN RESULTS")
        print("="*80)
        
        # Print Python file imports
        if self.scan_results["python_files"]:
            print("\nPython Files Imports:")
            print("-"*80)
            
            for file_path, imports in sorted(self.scan_results["python_files"].items()):
                print(f"\nFile: {file_path}")
                if imports:
                    for package_name, info in sorted(imports.items()):
                        valid_mark = "✓" if info["valid_on_pypi"] else "✗"
                        status = f"Valid on PyPI: {valid_mark}"
                        if info["valid_on_pypi"]:
                            status += f" (Latest: {info['latest_version']})"
                        
                        if info.get("typosquatting_match") and info["typosquatting_match"] != "None":
                            print(f"Typosquatting suspicion: similar to {info['typosquatting_match']}")

                        if "github_url" in info and info["github_url"] != "Not Available":
                            print(f"GitHub URL: {info['github_url']}")

                        if "github_info" in info:
                            github_info = info["github_info"]
                            print(f"Stars: {github_info.get('stars')}")
                            print(f"Open issues: {github_info.get('open_issues')}")
                            print(f"Creation date: {github_info.get('creation_date')}")

                        if "osv_vulnerabilities" in info and info["osv_vulnerabilities"]:
                            vulnerabilities = info["osv_vulnerabilities"].get("vulns", [])
                            if vulnerabilities:
                                vuln_count = len(vulnerabilities)
                                status += f" | Vulnerabilities: {vuln_count} found"
                            else:
                                status += f" | No known vulnerabilities found"
                        else:
                            status += f" | Vulnerability info unavailable"
                        print(f"  - {package_name}: {status}")
                else:
                    print("  No imports found")
        else:
            print("\nNo Python files found")
        
        # Print requirements.txt dependencies
        if self.scan_results["requirements_files"]:
            print("\nRequirements Files:")
            print("-"*80)
            
            for file_path, requirements in sorted(self.scan_results["requirements_files"].items()):
                print(f"\nFile: {file_path}")
                if requirements:
                    for package_name, info in sorted(requirements.items()):
                        valid_mark = "✓" if info["valid_on_pypi"] else "✗"
                        latest_mark = "✓" if info["is_latest"] else "✗"
                        status = f"({info['version']}) - Valid: {valid_mark}"
                        status += f", Latest: {latest_mark} (Latest available: {info['latest_version']})"

                        if info.get("typosquatting_match") and info["typosquatting_match"] != "None":
                            print(f"Typosquatting suspicion: similar to {info['typosquatting_match']}")

                        if "github_url" in info and info["github_url"] != "Not Available":
                            print(f"GitHub URL: {info['github_url']}")

                        if "github_info" in info:
                            github_info = info["github_info"]
                            print(f"Stars: {github_info.get('stars')}")
                            print(f"Open issues: {github_info.get('open_issues')}")
                            print(f"Creation date: {github_info.get('creation_date')}")

                        if "osv_vulnerabilities" in info and info["osv_vulnerabilities"]:
                            vulnerabilities = info["osv_vulnerabilities"].get('vulns', [])
                            if vulnerabilities:
                                vuln_count = len(vulnerabilities)
                                status += f" | Vulnerabilities: {vuln_count} found"
                            else:
                                status += f" | No known vulnerabilities found"
                        else:
                            status += f" | Vulnerability info unavailable"
                        print(f"  - {package_name}: {status}")
                else:
                    print("  No requirements found")
        else:
            print("\nNo requirements.txt files found")

# Levenshtein distance function to measure similarity between package names
def levenshtein_distance(s1, s2):
    """
    Calculate the Levenshtein distance between two strings.

    This metric is crucial for typosquatting detection as it measures the minimum number 
    of single-character edits (insertions, deletions, substitutions) required to change 
    one string into another - precisely the types of small changes attackers make when 
    creating deceptive package names (e.g., 'numpy' vs 'nunpy').
    """
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    
    if len(s2) == 0:
        return len(s1)
    
    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    
    return previous_row[-1]



    
def similarity_ratio(s1, s2):
    """
    Calculate string similarity ratio using SequenceMatcher.
    Complementary to Levenshtein distance, this ratio provides a normalized similarity score 
    (0.0-1.0) that helps detect typosquatting variants with similar character patterns but 
    potentially different lengths. It's particularly effective at catching more sophisticated 
    typosquatting attempts like 'tensorflow' vs 'tensor-flow' that might have a larger edit 
    distance but still look visually similar to developers.
    """
    return SequenceMatcher(None, s1, s2).ratio()


def main():
    """Main function to run the dependency scanner."""
    if len(sys.argv) > 1:
        folder_path = sys.argv[1]
    else:
        folder_path = "code"  # Default folder name where python files are located
    
    try:
        print("Scanning dependencies. This may take a moment...")
        scanner = DependencyScanner(folder_path)
        scanner.scan()
        scanner.print_results()
    except Exception as e:
        print(f"Error: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()