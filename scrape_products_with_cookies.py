import os
import json
import csv
import time
from datetime import datetime
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
import pandas as pd

def load_auth_data(auth_file='cookies.json'):
    """Load authentication data (cookies, localStorage, sessionStorage) from JSON file"""
    try:
        with open(auth_file, 'r') as f:
            data = json.load(f)
            
            # Handle both old format (just cookies) and new format (full auth data)
            if isinstance(data, list):
                # Old format - just cookies
                return {'cookies': data, 'localStorage': {}, 'sessionStorage': {}}
            else:
                # New format - full auth data
                return data
    except FileNotFoundError:
        print(f"Error: {auth_file} not found. Please run login script first.")
        return None

def load_product_codes(csv_file='airr_sku_rows.csv'):
    """Load product codes from CSV file"""
    try:
        df = pd.read_csv(csv_file)
        product_codes = df['Product code'].astype(str).tolist()
        print(f"Loaded {len(product_codes)} product codes from {csv_file}")
        return product_codes
    except Exception as e:
        print(f"Error loading product codes: {e}")
        return []

def scrape_product_details(page, product_code, retry_count=3):
    """
    Scrape details for a single product using its product code
    Returns a dictionary with product information
    """
    product_data = {
        'product_code': product_code,
        'product_name': None,
        'price': None,
        'availability': None,
        'location_availability': {},
        'description': None,
        'category': None,
        'brand': None,
        'image_url': None,
        'stock_status': None,
        'scrape_status': 'pending',
        'error_message': None
    }
    
    for attempt in range(retry_count):
        try:
            # Direct product URL (discovered from site exploration)
            product_url = f'https://orderonline.airr.com.au/product/{product_code}'
            product_found = False
            
            try:
                response = page.goto(product_url, wait_until='domcontentloaded', timeout=15000)
                page.wait_for_timeout(2000)
                
                # Check if page loaded successfully
                if response and response.status == 200:
                    page_title = page.title().lower()
                    
                    # Check if we're actually on a product page
                    if 'login' not in page_title and 'error' not in page_title:
                        product_found = True
                        
            except Exception as e:
                print(f"  ✗ Direct URL failed: {str(e)[:100]}")
            
            if not product_found:
                # Try using search functionality
                print(f"  Trying search for product code: {product_code}")
                page.goto('https://orderonline.airr.com.au/', wait_until='domcontentloaded', timeout=15000)
                page.wait_for_timeout(2000)
                
                # Try to find and use search box
                search_selectors = [
                    'input[type="search"]',
                    'input[name*="search"]',
                    'input[placeholder*="Search"]',
                    'input[id*="search"]',
                    '#search',
                    '.search-input'
                ]
                
                for selector in search_selectors:
                    try:
                        search_box = page.locator(selector).first
                        if search_box.is_visible(timeout=2000):
                            search_box.fill(product_code)
                            search_box.press('Enter')
                            page.wait_for_timeout(3000)
                            product_found = True
                            break
                    except:
                        continue
            
            if product_found:
                # Extract product information
                
                # Product Name - try to get the main heading
                name_selectors = [
                    'h1.product-name',
                    'h1[class*="product"]',
                    '.product-name h1',
                    'h1',
                ]
                for selector in name_selectors:
                    try:
                        name_elem = page.locator(selector).first
                        if name_elem.is_visible(timeout=2000):
                            name_text = name_elem.inner_text().strip()
                            # Clean up the name
                            if name_text and len(name_text) > 0 and len(name_text) < 200:
                                product_data['product_name'] = name_text
                                break
                    except:
                        continue
                
                # Price - look for specific price elements
                price_selectors = [
                    'span[class*="price"]:not([class*="RRP"])',
                    '.current-price',
                    '.price-tag',
                    '[data-price]',
                ]
                for selector in price_selectors:
                    try:
                        price_elem = page.locator(selector).first
                        if price_elem.is_visible(timeout=2000):
                            price_text = price_elem.inner_text().strip()
                            # Clean up price text
                            import re
                            # Extract just the price value (e.g., "$850.00ex GST")
                            price_match = re.search(r'\$[\d,]+\.?\d*\s*(?:ex|inc)?\s*(?:GST)?', price_text, re.IGNORECASE)
                            if price_match:
                                product_data['price'] = price_match.group(0).strip()
                            else:
                                product_data['price'] = price_text[:50]  # Fallback
                            break
                    except:
                        continue
                
                # Availability / Stock Status - look for stock table or availability info
                try:
                    # Look for availability table or section
                    avail_section = page.locator('div:has-text("Availability")').first
                    if avail_section.is_visible(timeout=2000):
                        avail_text = avail_section.inner_text().strip()
                        # Parse availability
                        import re
                        local_match = re.search(r'Local[\s\n]+(\d+)', avail_text)
                        other_match = re.search(r'Other[\s\n]+(\d+)', avail_text)
                        
                        if local_match:
                            product_data['location_availability']['Local'] = local_match.group(1)
                        if other_match:
                            product_data['location_availability']['Other'] = other_match.group(1)
                        
                        # Set simple availability status
                        local_qty = int(local_match.group(1)) if local_match else 0
                        other_qty = int(other_match.group(1)) if other_match else 0
                        total_qty = local_qty + other_qty
                        
                        if total_qty > 0:
                            product_data['availability'] = f'In Stock ({total_qty} available)'
                            product_data['stock_status'] = 'In Stock'
                        else:
                            product_data['availability'] = 'Out of Stock'
                            product_data['stock_status'] = 'Out of Stock'
                except:
                    pass
                
                # Description - look for product information tab
                desc_selectors = [
                    'div[id*="product-info"]',
                    'div[class*="product-info"]',
                    '.tab-content p',
                    '.product-description p'
                ]
                for selector in desc_selectors:
                    try:
                        desc_elem = page.locator(selector).first
                        if desc_elem.is_visible(timeout=2000):
                            desc_text = desc_elem.inner_text().strip()
                            # Clean and limit description
                            if desc_text and len(desc_text) > 10:
                                product_data['description'] = desc_text[:500]
                                break
                    except:
                        continue
                
                # Category/Brand (if visible)
                category_selectors = [
                    '.category',
                    '.breadcrumb',
                    '[class*="category"]',
                    '.product-category'
                ]
                for selector in category_selectors:
                    try:
                        cat_elem = page.locator(selector).first
                        if cat_elem.is_visible(timeout=2000):
                            product_data['category'] = cat_elem.inner_text().strip()
                            break
                    except:
                        continue
                
                # Image URL
                try:
                    img = page.locator('img[class*="product"], .product-image img, .product img').first
                    if img.is_visible(timeout=2000):
                        product_data['image_url'] = img.get_attribute('src')
                except:
                    pass
                
                # Try to find location-specific availability
                try:
                    # Look for any tables or lists showing stock by location
                    location_elements = page.locator('[class*="location"], [class*="warehouse"], [class*="branch"]').all()
                    for elem in location_elements[:10]:  # Limit to first 10 to avoid too much data
                        try:
                            text = elem.inner_text().strip()
                            if text and ':' in text:
                                parts = text.split(':', 1)
                                location = parts[0].strip()
                                status = parts[1].strip()
                                product_data['location_availability'][location] = status
                        except:
                            continue
                except:
                    pass
                
                product_data['scrape_status'] = 'success'
                print(f"  ✓ Successfully scraped: {product_data['product_name'] or 'Unknown Product'}")
                
            else:
                product_data['scrape_status'] = 'not_found'
                product_data['error_message'] = 'Product page not found'
                print(f"  ✗ Product not found")
            
            return product_data
            
        except Exception as e:
            error_msg = str(e)[:200]
            print(f"  ✗ Attempt {attempt + 1} failed: {error_msg}")
            product_data['error_message'] = error_msg
            
            if attempt < retry_count - 1:
                print(f"  Retrying in 2 seconds...")
                time.sleep(2)
            else:
                product_data['scrape_status'] = 'error'
    
    return product_data

def scrape_all_products(product_codes, auth_data, output_file='scraped_products.csv', 
                        checkpoint_file='scrape_checkpoint.json', batch_size=50):
    """
    Scrape all products with checkpoint/resume capability
    """
    print(f"\n{'='*60}")
    print(f"Starting product scraping session")
    print(f"Total products to scrape: {len(product_codes)}")
    print(f"Output file: {output_file}")
    print(f"{'='*60}\n")
    
    # Load checkpoint if exists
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
        # Launch browser
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        
        # Add cookies
        cookies = auth_data.get('cookies', [])
        if cookies:
            context.add_cookies(cookies)
        
        page = context.new_page()
        
        try:
            # Navigate to site
            print("Loading site with authentication...")
            page.goto('https://orderonline.airr.com.au/', timeout=30000)
            
            # Set localStorage data
            local_storage = auth_data.get('localStorage', {})
            if local_storage:
                for key, value in local_storage.items():
                    page.evaluate(f'localStorage.setItem("{key}", {json.dumps(value)})')
                print(f"✓ Set {len(local_storage)} localStorage items")
            
            # Set sessionStorage data
            session_storage = auth_data.get('sessionStorage', {})
            if session_storage:
                for key, value in session_storage.items():
                    page.evaluate(f'sessionStorage.setItem("{key}", {json.dumps(value)})')
                print(f"✓ Set {len(session_storage)} sessionStorage items")
            
            # Reload page to activate all authentication
            page.reload(wait_until='networkidle')
            print("✓ Logged in successfully\n")
            time.sleep(2)
            
            # Scrape products
            for index, product_code in enumerate(product_codes[start_index:], start=start_index):
                print(f"[{index + 1}/{len(product_codes)}] Scraping product: {product_code}")
                
                product_data = scrape_product_details(page, product_code)
                scraped_data.append(product_data)
                
                # Save checkpoint every batch_size products
                if (index + 1) % batch_size == 0:
                    save_results(scraped_data, output_file, start_index)
                    
                    # Save checkpoint
                    with open(checkpoint_file, 'w') as f:
                        json.dump({'last_index': index, 'timestamp': datetime.now().isoformat()}, f)
                    
                    print(f"\n✓ Checkpoint saved at product #{index + 1}")
                    print(f"  Progress: {((index + 1) / len(product_codes)) * 100:.1f}%\n")
                
                # Small delay to be respectful to server
                time.sleep(1)
            
            # Final save
            save_results(scraped_data, output_file, start_index)
            
            # Remove checkpoint file on completion
            if os.path.exists(checkpoint_file):
                os.remove(checkpoint_file)
            
            print(f"\n{'='*60}")
            print(f"Scraping completed!")
            print(f"Total products processed: {len(scraped_data)}")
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
    """Save scraped data to CSV file"""
    if not scraped_data:
        return
    
    # Flatten location availability into separate columns
    flattened_data = []
    for item in scraped_data:
        flat_item = {k: v for k, v in item.items() if k != 'location_availability'}
        
        # Add location availability as separate columns
        if item['location_availability']:
            for location, status in item['location_availability'].items():
                flat_item[f'location_{location}'] = status
        
        flattened_data.append(flat_item)
    
    df = pd.DataFrame(flattened_data)
    
    # If starting from checkpoint, append to existing file
    if start_index > 0 and os.path.exists(output_file):
        df.to_csv(output_file, mode='a', header=False, index=False, encoding='utf-8')
    else:
        df.to_csv(output_file, index=False, encoding='utf-8')
    
    print(f"  Saved {len(scraped_data)} products to {output_file}")

def main():
    """Main execution function"""
    # Load authentication data
    print("Loading authentication data...")
    auth_data = load_auth_data('cookies.json')
    if not auth_data:
        return
    
    cookies_count = len(auth_data.get('cookies', []))
    ls_count = len(auth_data.get('localStorage', {}))
    ss_count = len(auth_data.get('sessionStorage', {}))
    print(f"✓ Loaded auth data: {cookies_count} cookies, {ls_count} localStorage items, {ss_count} sessionStorage items\n")
    
    # Load product codes
    print("Loading product codes...")
    product_codes = load_product_codes('airr_sku_rows.csv')
    if not product_codes:
        return
    
    # Start scraping
    scraped_data = scrape_all_products(
        product_codes=product_codes,
        auth_data=auth_data,
        output_file='scraped_products.csv',
        checkpoint_file='scrape_checkpoint.json',
        batch_size=50  # Save progress every 50 products
    )
    
    # Print summary statistics
    if scraped_data:
        success_count = sum(1 for item in scraped_data if item['scrape_status'] == 'success')
        not_found_count = sum(1 for item in scraped_data if item['scrape_status'] == 'not_found')
        error_count = sum(1 for item in scraped_data if item['scrape_status'] == 'error')
        
        print("\nSummary:")
        print(f"  Successfully scraped: {success_count}")
        print(f"  Not found: {not_found_count}")
        print(f"  Errors: {error_count}")
        print(f"  Total: {len(scraped_data)}")

if __name__ == "__main__":
    main()
