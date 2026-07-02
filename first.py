from playwright.sync_api import sync_playwright
from curl_cffi import requests
import jmespath
import time
import gzip              
import mysql.connector  

URL = "https://in.trip.com/"

NUM_BROWSERS = 1
TABS_PER_BROWSER = 1

# --- DATABASE OPERATIONS ---
def save_urls_to_mysql(url_list):
    try:
        # Connect to MySQL with your specified credentials
        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password="actowiz",
            database="trip"
        )
        cursor = conn.cursor()
        
        # Ensure the target table exists structurally
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS hotels (
                id INT AUTO_INCREMENT PRIMARY KEY,
                url VARCHAR(765) UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Batch insert using INSERT IGNORE to skip existing duplicate links safely
        insert_query = "INSERT IGNORE INTO hotels (url) VALUES (%s)"
        data_to_insert = [(url,) for url in url_list]
        
        cursor.executemany(insert_query, data_to_insert)
        conn.commit()
        print(f"Successfully processed and stored database records.")
        
    except mysql.connector.Error as err:
        print(f"MySQL Error encountered: {err}")
    finally:
        if 'conn' in locals() and conn.is_connected():
            cursor.close()
            conn.close()


with sync_playwright() as p:
    browsers = []

    for b in range(NUM_BROWSERS):
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        print(f"Browser {b+1} started")

        for t in range(TABS_PER_BROWSER):
            page = context.new_page()

            try:
                page.goto(URL, wait_until="domcontentloaded", timeout=60000)
                print(f"Browser {b+1} - Tab {t+1} opened")

                dest_input = page.locator("//input[contains(@id,'destinationInput')]")
                dest_input.wait_for(timeout=10000)
                dest_input.fill("Ahmedabad")
               
                page.locator("#checkInInput").click()
                page.wait_for_timeout(1500)  

                page.locator("//span[text()='10'] | //div[text()='10']").first.click()
                page.wait_for_timeout(1000)

                page.locator("//span[text()='15'] | //div[text()='15']").first.click()
                page.locator("button:has-text('Search')").click()
                time.sleep(5)
                            
                headers = {
                    'accept': 'application/json',
                    'accept-language': 'en-US,en;q=0.9',
                    'cache-control': 'no-cache',
                    'content-type': 'application/json',
                    'origin': 'https://in.trip.com',
                    'referer': 'https://in.trip.com/',
                    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Safari/537.36',
                }

                json_data = {
                    'queryInfo': {'keyword': 'Ahmedabad', 'actionType': 'destination'},
                    'head': {
                        'platform': 'PC', 'cver': '0', 'cid': '1782889179013.a9f5njKZDJcP',
                        'bu': 'IBU', 'group': 'trip', 'locale': 'en-IN', 'region': 'IN',
                        'timezone': '5.5', 'currency': 'INR', 'pageId': '10320668088',
                        'vid': '1782889179013.a9f5njKZDJcP', 'isSSR': False,
                        'extension': [{'name': 'cityId', 'value': ''}, {'name': 'checkIn', 'value': ''}, {'name': 'checkOut', 'value': ''}]
                    },
                }

                response = requests.post(
                    'https://in.trip.com/restapi/soa2/34951/getHotelKeywords',
                    headers=headers,
                    json=json_data,
                )

                json_data = response.json()
                page.wait_for_timeout(5000)

                title_part = jmespath.search("data.mainKeywordList.keywords[0].keyword.keywordContentInfo.displayTexts[?key=='TITLE'].value | [0]", json_data)
                subtitle_part = jmespath.search("data.mainKeywordList.keywords[0].keyword.keywordContentInfo.displayTexts[?key=='SUB_TITLE'].value | [0]", json_data)

                if title_part and subtitle_part:
                    combined_title = f"{title_part}, {subtitle_part}"
                elif title_part:
                    combined_title = title_part
                else:
                    combined_title = "Ahmedabad"

                print(f"Target Text Created: {combined_title}")

                page.locator("//input[contains(@id,'destinationInput')]").fill(combined_title)
                
                # Use a locator framework that catches the button state cleanly
                search_button = page.locator("button:has-text('Search'), [class*='btn-solid-primary']").first
                search_button.click()

                # --- SCROLL AND CLICK SEARCH LOOP ---
                print("Waiting for hotel result listings layout to paint...")
                page.wait_for_selector("//a[contains(@class,'hotelName')]", timeout=20000)
                page.wait_for_timeout(3000)

                base = "https://in.trip.com"
                unique_urls = set()
                last_count = 0
                no_change_count = 0

                print("Beginning scroll-and-search routine to gather 100 links...")

                for scroll_iteration in range(120):
                    if len(unique_urls) >= 100:
                        print("Target of 100 unique URLs successfully captured!")
                        break

                    # 1. Capture links currently visible in the DOM
                    links = page.locator("//a[contains(@class,'hotelName')]")
                    current_visible_count = links.count()

                    for i in range(current_visible_count):
                        try:
                            href = links.nth(i).get_attribute("href")
                            if href:
                                full_url = base + href if href.startswith("/") else href
                                if len(unique_urls) < 100:
                                    unique_urls.add(full_url)
                                else:
                                    break
                        except Exception:
                            continue

                    print(f"Iteration {scroll_iteration + 1}: Stored {len(unique_urls)} unique URLs...")

                    # Break if absolutely stuck after multiple attempts
                    if len(unique_urls) == last_count:
                        no_change_count += 1
                        if no_change_count >= 15:  
                            print("Data stream dried up or structural end reached.")
                            break
                    else:
                        no_change_count = 0

                    last_count = len(unique_urls)

                    if current_visible_count > 0:
                        try:
                            last_card = links.nth(current_visible_count - 1)
                            last_card.scroll_into_view_if_needed()
                        except Exception:
                            pass

                    # 3. Simulate natural scrolling
                    page.mouse.wheel(0, 400)
                    page.wait_for_timeout(1000)

                    try:
                        search_btn = page.locator("xpath=//button[.//span[text()='Search']]")
                        if search_btn.is_visible():
                            print(" -> Search button found. Clicking to load more...")
                            search_btn.click()
                            page.wait_for_timeout(3000) 
                    except Exception:
                        pass

                    page.mouse.wheel(0, -50)
                    page.wait_for_timeout(1500)

                print(f"\n--- Found {len(unique_urls)} Unique Hotel Links Total ---")
                for index, url in enumerate(sorted(list(unique_urls)), start=1):
                    print(f"[{index}] {url}")
                print("---------------------------------------------------\n")
                
                print("Compressing and saving current page content...")
                page_html = page.content()
                
                # FIX: Use forward slashes for the directory or a clean separator join
                import os
                target_directory = r"D:\pagesave\trip"
                
                # Optional: Automatically create the folder if it does not exist yet
                os.makedirs(target_directory, exist_ok=True)
                
                # os.path.join safely constructs the path without mixing up escape characters
                gzip_filename = os.path.join(target_directory, f"trip_page_{int(time.time())}.html.gz")
                
                with gzip.open(gzip_filename, "wb") as f:
                    f.write(page_html.encode("utf-8"))
                print(f"Saved compressed layout snapshot to: {gzip_filename}")
                
                # 2. Database Creation & Entry Insertion
                print("Initializing database transmission...")
                save_urls_to_mysql(list(unique_urls))

            except Exception as e:
                print(f"Browser {b+1} - Tab {t+1} failed: {e}")

        browsers.append(browser)

    input("Press Enter to close all browsers...")

    for browser in browsers:
        browser.close()