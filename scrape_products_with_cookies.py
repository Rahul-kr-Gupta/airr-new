import os
import json
import time
import re
from datetime import datetime
from playwright.sync_api import sync_playwright
import pandas as pd

def load_auth_data(auth_file='cookies.json'):
    """Load authentication data from JSON file"""
    try:
        with open(auth_file, 'r') as f:
            data = json.load(f)
            if isinstance(data, list):
                return {'cookies': data, 'localStorage': {}, 'sessionStorage': {}}
            else:
                return data
    except FileNotFoundError:
        print(f"Error: {auth_file} not found. Please run login script first.")
        return None

def load_product_codes(csv_file='airr_sku_rows.csv'):
    """Load product codes from CSV file"""
    try:
        df = pd.read_csv(csv_file)
        product_codes = df['Product code'].astype(str).tolist()
        product_codes = [code.replace('.0', '') if code.endswith('.0') else code for code in product_codes]
        print(f"Loaded {len(product_codes)} product codes from {csv_file}")
        return product_codes
    except Exception as e:
        print(f"Error loading product codes: {e}")
        return []

def refresh_authentication(page):
    """Refresh authentication by re-logging in"""
    print("\n🔄 Refreshing authentication...")
    try:
        USERNAME = os.getenv('airr_USERNAME')
        PASSWORD = os.getenv('airr_PASSWORD')
        
        if not USERNAME or not PASSWORD:
            print("  ✗ Credentials not found")
            return False
        
        page.goto('https://orderonline.airr.com.au/', timeout=30000)
        page.wait_for_timeout(2000)
        
        username_field = page.locator('input[type="text"], input[name*="user"], input[id*="user"]').first
        username_field.fill(USERNAME)
        
        password_field = page.locator('input[type="password"]').first
        password_field.fill(PASSWORD)
        
        login_button = page.locator('button[type="submit"], input[type="submit"], button:has-text("Login")').first
        login_button.click()
        
        page.wait_for_load_state('networkidle', timeout=30000)
        page.wait_for_timeout(3000)
        
        print("  ✓ Authentication refreshed successfully")
        return True
        
    except Exception as e:
        print(f"  ✗ Failed to refresh: {str(e)[:100]}")
        return False

def scrape_product_details(page, product_code):
    """Scrape product details including all warehouse availability"""
    product_data = {
        'product_code': product_code,
        'product_name': None,
        'price': None,
        'availability_locations': [],
        'scrape_status': 'pending',
        'error_message': None
    }
    
    try:
        # Navigate to product page
        product_url = f'https://orderonline.airr.com.au/product/{product_code}'
        response = page.goto(product_url, wait_until='domcontentloaded', timeout=15000)
        page.wait_for_timeout(2000)
        
        if not response or response.status != 200:
            raise Exception(f"HTTP {response.status if response else 'N/A'}")
        
        page_title = page.title().lower()
        if 'login' in page_title or 'error' in page_title:
            raise Exception("Not authenticated or product not found")
        
        # Extract product name
        try:
            name_elem = page.locator('h1').first
            if name_elem.is_visible(timeout=2000):
                product_data['product_name'] = name_elem.inner_text().strip()
        except:
            pass
        
        # Extract price
        try:
            price_elem = page.locator('span[class*="price"]:not([class*="RRP"])').first
            if price_elem.is_visible(timeout=2000):
                price_text = price_elem.inner_text().strip()
                price_match = re.search(r'\$[\d,]+\.?\d*\s*(?:ex|inc)?\s*(?:GST)?', price_text, re.IGNORECASE)
                if price_match:
                    product_data['price'] = price_match.group(0).strip()
        except:
            pass
        
        # Click Check button to load warehouse availability
        try:
            check_button = page.locator('button:has-text("Check"), a:has-text("Check")').first
            if check_button.is_visible(timeout=2000):
                check_button.click()
                page.wait_for_timeout(3000)  # Wait for warehouse data to load
        except:
            pass
        
        # Extract warehouse availability data
        # Look for tables, lists, or sections with warehouse/location data
        try:
            # Try to find availability table or warehouse list
            warehouse_elements = page.locator('[class*="warehouse"], [class*="location"], [class*="availability"]').all()
            
            for elem in warehouse_elements[:15]:  # Limit to avoid too much data
                try:
                    text = elem.inner_text().strip()
                    if text and len(text) < 500:  # Reasonable size
                        # Try to parse warehouse data
                        # Common patterns: "Sydney: 100", "SYD - 50 available", etc.
                        lines = text.split('\n')
                        for line in lines:
                            if any(keyword in line.lower() for keyword in ['sydney', 'melbourne', 'brisbane', 'adelaide', 'perth', 'syd', 'mel', 'bri', 'ade', 'per']):
                                # Try to extract location and quantity
                                parts = re.split(r'[:\-]', line)
                                if len(parts) >= 2:
                                    location = parts[0].strip()
                                    qty_text = parts[1].strip()
                                    qty_match = re.search(r'(\d+)', qty_text)
                                    if qty_match:
                                        qty = int(qty_match.group(1))
                                        product_data['availability_locations'].append({
                                            'location_name': location,
                                            'qty_available': qty
                                        })
                except:
                    continue
        except:
            pass
        
        # If no warehouse data found, try to get basic availability
        if not product_data['availability_locations']:
            try:
                avail_section = page.locator('div:has-text("Availability")').first
                if avail_section.is_visible(timeout=2000):
                    avail_text = avail_section.inner_text().strip()
                    local_match = re.search(r'Local[\s\n]+(\d+)', avail_text)
                    other_match = re.search(r'Other[\s\n]+(\d+)', avail_text)
                    
                    if local_match:
                        product_data['availability_locations'].append({
                            'location_name': 'Local',
                            'qty_available': int(local_match.group(1))
                        })
                    if other_match:
                        product_data['availability_locations'].append({
                            'location_name': 'Other',
                            'qty_available': int(other_match.group(1))
                        })
            except:
                pass
        
        product_data['scrape_status'] = 'success'
        print(f"  ✓ {product_data['product_name'] or 'Product'} - {len(product_data['availability_locations'])} locations")
        
    except Exception as e:
        product_data['scrape_status'] = 'error'
        product_data['error_message'] = str(e)[:200]
        print(f"  ✗ Error: {str(e)[:100]}")
    
    return product_data

def scrape_all_products(product_codes, auth_data, output_file='airr_product_data.csv', 
                        checkpoint_file='scrape_checkpoint.json', batch_size=50, refresh_interval=100):
    """Scrape all products with auto-refresh and checkpoint/resume"""
    print(f"\n{'='*60}")
    print(f"Starting product scraping session")
    print(f"Total products: {len(product_codes)}")
    print(f"Output file: {output_file}")
    print(f"Auth refresh: every {refresh_interval} products")
    print(f"{'='*60}\n")
    
    scraped_data = []
    start_index = 0
    
    if os.path.exists(checkpoint_file):
        try:
            with open(checkpoint_file, 'r') as f:
                checkpoint = json.load(f)
                start_index = checkpoint.get('last_index', 0) + 1
                print(f"Resuming from checkpoint at product #{start_index}")
        except:
            pass
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        
        cookies = auth_data.get('cookies', [])
        if cookies:
            context.add_cookies(cookies)
        
        page = context.new_page()
        
        try:
            page.goto('https://orderonline.airr.com.au/', timeout=30000)
            
            local_storage = auth_data.get('localStorage', {})
            if local_storage:
                for key, value in local_storage.items():
                    page.evaluate(f'localStorage.setItem("{key}", {json.dumps(value)})')
            
            page.reload(wait_until='networkidle')
            print("✓ Logged in successfully\n")
            time.sleep(2)
            
            for index, product_code in enumerate(product_codes[start_index:], start=start_index):
                # Auto-refresh authentication every N products
                if index > 0 and index % refresh_interval == 0:
                    if refresh_authentication(page):
                        print(f"  Continuing with refreshed session...\n")
                    else:
                        print("  ⚠ Warning: Could not refresh, continuing...\n")
                
                print(f"[{index + 1}/{len(product_codes)}] Scraping: {product_code}")
                
                product_data = scrape_product_details(page, product_code)
                scraped_data.append(product_data)
                
                if (index + 1) % batch_size == 0:
                    save_results(scraped_data, output_file, start_index)
                    
                    with open(checkpoint_file, 'w') as f:
                        json.dump({'last_index': index, 'timestamp': datetime.now().isoformat()}, f)
                    
                    print(f"\n✓ Checkpoint saved at #{index + 1}")
                    print(f"  Progress: {((index + 1) / len(product_codes)) * 100:.1f}%\n")
                
                time.sleep(0.5)
            
            save_results(scraped_data, output_file, start_index)
            
            if os.path.exists(checkpoint_file):
                os.remove(checkpoint_file)
            
            print(f"\n{'='*60}")
            print(f"Scraping completed!")
            print(f"Total products: {len(scraped_data)}")
            print(f"Results saved to: {output_file}")
            print(f"{'='*60}\n")
            
        except Exception as e:
            print(f"\n✗ Fatal error: {e}")
            save_results(scraped_data, output_file, start_index)
            print(f"Partial results saved to: {output_file}")
            
        finally:
            browser.close()
    
    return scraped_data

def save_results(scraped_data, output_file, start_index=0):
    """Save scraped data to CSV - one row per product-location"""
    if not scraped_data:
        return
    
    flattened_rows = []
    
    for item in scraped_data:
        if item['availability_locations']:
            for location in item['availability_locations']:
                row = {
                    'product_code': item['product_code'],
                    'product_name': item['product_name'],
                    'price': item['price'],
                    'location_name': location.get('location_name'),
                    'qty_available': location.get('qty_available'),
                    'scrape_status': item['scrape_status'],
                    'error_message': item['error_message']
                }
                flattened_rows.append(row)
        else:
            row = {
                'product_code': item['product_code'],
                'product_name': item['product_name'],
                'price': item['price'],
                'location_name': None,
                'qty_available': None,
                'scrape_status': item['scrape_status'],
                'error_message': item['error_message']
            }
            flattened_rows.append(row)
    
    df = pd.DataFrame(flattened_rows)
    
    if start_index > 0 and os.path.exists(output_file):
        df.to_csv(output_file, mode='a', header=False, index=False, encoding='utf-8')
    else:
        df.to_csv(output_file, index=False, encoding='utf-8')
    
    print(f"  Saved {len(flattened_rows)} rows ({len(scraped_data)} products) to {output_file}")

def main():
    """Main execution"""
    print("Loading authentication data...")
    auth_data = load_auth_data('cookies.json')
    if not auth_data:
        return
    
    cookies_count = len(auth_data.get('cookies', []))
    ls_count = len(auth_data.get('localStorage', {}))
    print(f"✓ Loaded: {cookies_count} cookies, {ls_count} localStorage items\n")
    
    print("Loading product codes...")
    product_codes = load_product_codes('airr_sku_rows.csv')
    if not product_codes:
        return
    
    scraped_data = scrape_all_products(
        product_codes=product_codes,
        auth_data=auth_data,
        output_file='airr_product_data.csv',
        checkpoint_file='scrape_checkpoint.json',
        batch_size=50,
        refresh_interval=100  # Refresh auth every 100 products
    )
    
    if scraped_data:
        success_count = sum(1 for item in scraped_data if item['scrape_status'] == 'success')
        error_count = sum(1 for item in scraped_data if item['scrape_status'] == 'error')
        total_locations = sum(len(item['availability_locations']) for item in scraped_data)
        
        print("\nSummary:")
        print(f"  Successful: {success_count}")
        print(f"  Errors: {error_count}")
        print(f"  Total products: {len(scraped_data)}")
        print(f"  Total location records: {total_locations}")

if __name__ == "__main__":
    main()
