# AIRR Login & Cookie Saver

## Overview
This project contains a Python script that automates logging into https://orderonline.airr.com.au/ and saves the complete cookie set for later use.

## Project Structure
- `login_and_save_cookies_.py` - Main script that performs login and saves cookies
- `cookies.json` - Output file containing all cookies (gitignored for security)
- `.gitignore` - Ensures sensitive data is not committed to version control

## How It Works
The script uses Playwright to:
1. Launch a headless Chrome browser
2. Navigate to the AIRR login page
3. Automatically fill in credentials from environment variables
4. Submit the login form
5. Extract all cookies after successful login
6. Save cookies to `cookies.json` with complete metadata (name, value, domain, path, expiration, security flags)

## Credentials
Credentials are securely stored in Replit Secrets:
- `airr_USERNAME` - The username for AIRR portal
- `airr_PASSWORD` - The password for AIRR portal

These are accessed via environment variables and never hardcoded in the script.

## Running the Script
You can run the script in two ways:

1. **Via Workflow**: Click the "Run" button in Replit, which executes the configured workflow
2. **Via Terminal**: `python login_and_save_cookies_.py`

## Output
After successful execution:
- `cookies.json` will contain all cookies in JSON format
- Console output will show the login progress and cookie count
- If errors occur, `error_screenshot.png` will be created for debugging

## Dependencies
- Python 3.11
- Playwright (with Chromium browser)
- python-dotenv
- System libraries for browser support (automatically installed)

## Recent Changes
- **Oct 31, 2025**: Initial project setup with Playwright-based login automation
