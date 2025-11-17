# Running AIRR Scraper on Ubuntu

## Quick Setup (5 Minutes)

### 1. Install Python and pip (if not already installed)

```bash
sudo apt update
sudo apt install python3 python3-pip python3-venv -y
```

Verify installation:
```bash
python3 --version  # Should show 3.9 or higher
pip3 --version
```

### 2. Download Project Files

Create a project folder and navigate to it:
```bash
mkdir -p ~/airr-scraper
cd ~/airr-scraper
```

Download all required files to this folder.

### 3. Install Python Dependencies

```bash
pip3 install -r requirements.txt
```

### 4. Install Playwright Browser

```bash
python3 -m playwright install chromium
python3 -m playwright install-deps chromium
```

If you get permission errors on the second command, run:
```bash
sudo python3 -m playwright install-deps chromium
```

### 5. Configure Credentials

Create your credentials file:
```bash
cp .env.example .env
nano .env
```

Edit the file to add your credentials:
```
# AIRR Website Credentials
airr_USERNAME=your_actual_username
airr_PASSWORD=your_actual_password

# Supabase PostgreSQL Database (optional - for automatic upload)
SUPABASE_HOST=aws-1-ap-south-1.pooler.supabase.com
SUPABASE_DBNAME=postgres
SUPABASE_USER=postgres.odpysbkgdzwcnwkrwrsw
SUPABASE_PASSWORD=IqxEqdiLbFJmEISw
SUPABASE_PORT=6543
```

Save and exit: `Ctrl+X`, then `Y`, then `Enter`

### 6. Run the Scraper

**Option A: Scrape only (save to CSV)**
```bash
python3 daily_scraper.py
```

Or use the shell script:
```bash
./run_scraper.sh
```

**Option B: Scrape + Upload to Database**
```bash
python3 scrape_and_upload.py
```

Or use the shell script:
```bash
./run_scraper_and_upload.sh
```

This will scrape all products AND automatically upload them to your Supabase database.

## Output

The scraper will run for 2-3 hours and create:
- `airr_product_data.csv` - Your scraped data (~30,000 rows)
- `cookies.json` - Authentication cookies (temporary)
- `scrape_checkpoint.json` - Progress checkpoint (auto-deleted when complete)

## Daily Automation with Cron

### Set up daily scraping at 5 PM

1. Open crontab editor:
```bash
crontab -e
```

2. Add one of these lines at the end:

**Option A: Scrape only (CSV output)**
```bash
0 17 * * * cd ~/airr-scraper && /usr/bin/python3 daily_scraper.py >> ~/airr-scraper/scraper.log 2>&1
```

**Option B: Scrape + Upload to Database (recommended)**
```bash
0 17 * * * cd ~/airr-scraper && /usr/bin/python3 scrape_and_upload.py >> ~/airr-scraper/scraper.log 2>&1
```

3. Save and exit

This will:
- Run daily at 5:00 PM
- Save logs to `scraper.log`
- Run automatically in the background
- (Option B) Upload data to database automatically

### Check cron logs

```bash
tail -f ~/airr-scraper/scraper.log
```

## Troubleshooting

### "ModuleNotFoundError: No module named 'playwright'"
```bash
pip3 install -r requirements.txt
```

### "playwright._impl._api_types.Error: Executable doesn't exist"
```bash
python3 -m playwright install chromium
```

### Permission errors with playwright install-deps
```bash
sudo python3 -m playwright install-deps chromium
```

### Check if scraper is running
```bash
ps aux | grep daily_scraper
```

### Kill stuck scraper
```bash
pkill -f daily_scraper
```

## File Locations

```
~/airr-scraper/
├── daily_scraper.py              # Main workflow script
├── scrape_products_with_cookies.py  # Scraper
├── login_and_save_cookies_.py    # Authentication
├── airr_sku_rows.csv             # Product codes (required)
├── requirements.txt              # Dependencies
├── .env                          # Your credentials
├── run_scraper.sh               # Quick-run script
├── cookies.json                  # Auto-generated
├── airr_product_data.csv        # Output file
└── scraper.log                   # Cron logs (if using cron)
```

## Testing

Test with just the login first:
```bash
python3 login_and_save_cookies_.py
```

Expected output:
```
Starting login process for user: your_username
✓ Playwright browsers ready
Navigating to login page...
✓ Success! Saved authentication data to cookies.json
```

Then run the full scraper:
```bash
python3 daily_scraper.py
```

## Performance

- **Duration**: 2-3 hours for all 2,968 products
- **CPU**: Low (mostly waiting for network)
- **RAM**: ~500MB
- **Disk**: ~10MB for output file

## System Requirements

- **Ubuntu**: 20.04 or higher
- **Python**: 3.9 or higher
- **RAM**: 2GB minimum
- **Disk**: 100MB free space
- **Internet**: Stable connection

## Tips

1. **Test with fewer products first**: Edit `airr_sku_rows.csv` to include only 5-10 products for testing

2. **Run in background**:
```bash
nohup python3 daily_scraper.py > scraper.log 2>&1 &
```

3. **Check progress**:
```bash
tail -f scraper.log
```

4. **Stop background process**:
```bash
pkill -f daily_scraper
```

## Security

- Never share your `.env` file
- Keep your AIRR password secure
- The `.gitignore` file prevents accidentally committing credentials
