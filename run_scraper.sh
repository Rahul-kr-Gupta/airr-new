#!/bin/bash
# Mac/Linux Shell Script to Run AIRR Scraper
# Run with: ./run_scraper.sh

echo "========================================"
echo "  AIRR Product Scraper - Daily Run"
echo "========================================"
echo ""

# Change to the script directory
cd "$(dirname "$0")"

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 is not installed"
    echo "Please install Python 3 from https://www.python.org/downloads/"
    exit 1
fi

echo "Starting daily scraper workflow..."
echo ""

# Run the daily scraper
python3 daily_scraper.py

echo ""
echo "========================================"
echo "  Scraping Complete"
echo "========================================"
echo ""
echo "Output saved to: airr_product_data.csv"
echo ""
