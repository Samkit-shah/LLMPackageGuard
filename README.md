# LLMPackageGuard

This is our proof of concept for detecting possible hallucinations in LLM generated code.

## Project Structure

```
LLMPackageGuard/
├── src/
│   ├── scanner/          # Main scanner implementation
│   │   └── scanner.py    # Core scanning logic for package analysis
│   └── api/              # API components
├── extension/            # Chrome extension for web integration
│   └── assets/
│       ├── css/         # Extension stylesheets
│       └── icons/       # Extension icons
├── data/ 
│   ├── corpus/          # Test corpus of LLM-generated code
│   └── txts/            # .txt of top packages
└── docs/
    └── images/          # Documentation images
```

## Components

1. **Scanner (`src/scanner/`)**: Core Python scanning engine that analyzes LLM-generated code for potentially malicious or outdated packages

2. **Chrome Extension (`extension/`)**: Browser extension that integrates with web-based LLM interfaces to scan generated code in real-time

3. **Data (`data/`)**: Contains test corpus (randomly generated code by LLMs and .txt files) used for analysis

## Usage

### Scanner

Run the dependency scanner to analyze Python files for potentially malicious or outdated packages:

```bash
# Navigate to the scanner directory
cd src/scanner

# Scan a specific directory
python scanner.py /path/to/your/python/project

# Scan the default directory - code/
python scanner.py
```

The scanner will:
- Analyze all Python files in the specified directory
- Check `requirements.txt` files if present  
- Generate a detailed report of findings

### Chrome Extension

1. Load the extension in Chrome from the `extension/` directory
2. Navigate to any LLM interface (ChatGPT, Claude, etc.)
3. The extension will automatically scan generated Python code for suspicious packages

## Working

<strong>Scanning the requirements.txt file.</strong>

![Scanning requirements.txt file](docs/images/scanner_requirements_file.png)

<strong>Extension scanning the results of ChatGPT generated code.</strong>

![Extension scanning LLM Generated code](docs/images/scanner_extension.png)

## Future work

1. Coming up with other markers that could give more insights into if a package is malicious or not.
2. Currently only Python is supported. Must extend this support to other languages.