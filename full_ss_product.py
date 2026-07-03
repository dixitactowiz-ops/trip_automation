import os
import time
import io
import random
from DrissionPage import ChromiumPage, ChromiumOptions
from PIL import Image

SCREENSHOT_DIR = "hotel_screenshots"
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

def process_single_hotel(url, hotel_id="manual_test"):
    start_time = time.time()
    
    print(f"\nTargeting Single URL for Hotel ID: {hotel_id}...")
    print(f"URL: {url}")

    co = ChromiumOptions()
    co.headless(False)  
    co.set_argument('--no-sandbox')
    co.set_argument('--disable-gpu')
    co.set_argument('--force-device-scale-factor=1')
    co.set_argument('--window-size=1366,1080')
    
    random_port = random.randint(9300, 9500)
    co.set_local_port(random_port)
    co.set_user_data_path(os.path.abspath(f"./drission_profile_{random_port}"))
    co.set_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

    page = ChromiumPage(co)
    
    try:
        page.get(url)
        print("-> Connecting to page...")
        page.wait.load_start(timeout=15)
        time.sleep(5) 

        # --- STEP 1: Initial rendering scroll (keeps tabs stable) ---
        print("-> Triggering initial layout rendering...")
        for _ in range(5):
            page.scroll.down(1000)
            time.sleep(0.4)
        page.run_js("window.scrollTo(0, 0);")
        time.sleep(1.5)

        # --- STEP 2: Expand "Show Remaining Room Types" ---
        print("-> Explicitly hunting for remaining room list buttons...")
        remaining_xpath = (
            "xpath://*[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'remaining') or "
            "contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'room types') or "
            "contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'show all')]"
        )
        
        remaining_buttons = page.eles(remaining_xpath)
        for btn in remaining_buttons:
            try:
                if btn:
                    w, h = btn.rect.size
                    if w == 0 or h == 0:
                        continue
                    btn.scroll.to_see()
                    time.sleep(0.2)
                    btn.click(by_js=True)
                    time.sleep(0.5)
            except Exception:
                continue

        # --- STEP 3: Expand sub-room rates ---
        print("-> Finding and expanding all sub-room rate dropdowns...")
        rate_dropdown_xpath = "xpath://div[contains(@class, 'foldButton') or contains(@class, 'toggle')]//*[contains(text(), 'more room') or contains(text(), 'rate')]"
        
        rate_buttons = page.eles(rate_dropdown_xpath)
        for btn in rate_buttons:
            try:
                if btn:
                    w, h = btn.rect.size
                    if w == 0 or h == 0:
                        continue
                    btn.scroll.to_see()
                    time.sleep(0.1)
                    btn.click(by_js=True)
            except Exception:
                continue

        # --- STEP 4: Structural Folding Loop ---
        print("-> Running structural container click check...")
        main_button_xpath = "xpath://div[contains(@class,'foldButton-fold') and @role='button']"
        main_click_count = 0
        while True:
            try:
                main_expand_btn = page.ele(main_button_xpath, timeout=2)
                if not main_expand_btn:
                    break
                w, h = main_expand_btn.rect.size
                if w == 0 or h == 0:
                    break
                main_expand_btn.click(by_js=True)
                time.sleep(2.0) 
                main_click_count += 1
                if main_click_count > 15:
                    break
            except Exception:
                break

        # Return to top to prepare for the capture sequence
        page.run_js("window.scrollTo(0, 0);")
        time.sleep(2)

        # --- JAVASCRIPT TARGETING SNIPPET ---
        # Explicitly targets your highlighted 'tabNavgation' classes alongside common headers
        hide_headers_js = """
        (function() {
            const selectors = [
                'header', 
                '[class*="header"]', 
                '[class*="Navbar"]', 
                '[class*="tabNavgation"]', 
                '[class*="tabNavgationPinned"]',
                '[class*="detailAnchor"]',
                '[class*="subHeader"]', 
                '[class*="anchorBar"]'
            ];
            selectors.forEach(selector => {
                document.querySelectorAll(selector).forEach(el => {
                    el.style.setProperty('display', 'none', 'important');
                });
            });
        })();
        """

        # --- STEP 5: Stitching Engine ---
        screenshot_path = os.path.join(SCREENSHOT_DIR, f"{hotel_id}.png")
        total_height = int(page.run_js("return Math.max(document.body.scrollHeight, document.body.offsetHeight, document.documentElement.scrollHeight);"))
        viewport_height = int(page.run_js("return window.innerHeight;"))
        
        print(f"-> Dynamic Check: Total Expanded Page Height is {total_height}px.")
        
        if total_height <= 6500:
            print("   [Strategy] Normal size verified. Running native capture...")
            page.get_screenshot(path=screenshot_path, full_page=True)
        else:
            print("   [Strategy] Massive page layout verified. Running target-switch stitch engine...")
            try:
                if total_height > 35000:
                    total_height = 35000  
                    
                current_scroll = 0
                memory_images = []
                
                while current_scroll < total_height:
                    # Handle Footer Slice Explicitly
                    if current_scroll + viewport_height > total_height:
                        remaining_pixels = total_height - current_scroll
                        if remaining_pixels <= 0:
                            break
                            
                        page.run_js(f"window.scrollTo(0, {total_height - viewport_height});")
                        time.sleep(0.8)
                        
                        img_bytes = page.get_screenshot(as_bytes=True, full_page=False)
                        if img_bytes:
                            full_img = Image.open(io.BytesIO(img_bytes))
                            crop_box = (0, viewport_height - remaining_pixels, full_img.width, viewport_height)
                            cropped_footer = full_img.crop(crop_box)
                            memory_images.append(cropped_footer)
                        break
                    
                    # Capture current frame view
                    page.run_js(f"window.scrollTo(0, {current_scroll});")
                    time.sleep(0.6)  
                    
                    img_bytes = page.get_screenshot(as_bytes=True, full_page=False)
                    if img_bytes:
                        opened_img = Image.open(io.BytesIO(img_bytes))
                        memory_images.append(opened_img)
                    
                    # --- CRITICAL SEQUENCE TIMING FIX ---
                    # If this was the first frame, it successfully captured the navigation header bar at the top.
                    # Run the hide injection now so it disappears completely for all subsequent scrolling steps.
                    if current_scroll == 0:
                        print("   -> First page header captured. Removing tab Navigation headers for all following scroll steps...")
                        page.run_js(hide_headers_js)
                        time.sleep(0.5)

                    current_scroll += viewport_height
                
                print(f"   Stitching {len(memory_images)} seamless frames flawlessly...")
                canvas_width = memory_images[0].width
                total_stitched_height = sum(img.height for img in memory_images)
                
                master_canvas = Image.new('RGB', (canvas_width, total_stitched_height))
                y_offset = 0
                for img in memory_images:
                    master_canvas.paste(img, (0, y_offset))
                    y_offset += img.height
                    img.close()
                
                master_canvas.save(screenshot_path)
                print(f"-> Success! Final image saved cleanly: {screenshot_path}")
                
            except Exception as stitch_err:
                print(f"-> Stitch failed: {stitch_err}. Saving viewport baseline.")
                page.get_screenshot(path=screenshot_path, full_page=False)
            
    except Exception as global_hotel_err:
        print(f"-> Critical failure processing URL: {global_hotel_err}")
    finally:
        try:
            page.quit()
        except:
            pass
        
        end_time = time.time()
        duration = end_time - start_time
        print("\n" + "="*40)
        print(f"Total Processing Time: {int(duration // 60)} min {int(duration % 60)} sec")
        print("="*40 + "\n")

if __name__ == "__main__":
    TARGET_URL = "https://in.trip.com/hotels/detail/?cityEnName=Bangkok&cityId=359&hotelId=47429268&checkIn=2026-07-03&checkOut=2026-07-04&adult=2&children=0&crn=1&ages=&curr=INR&barcurr=INR&hoteluniquekey=H4sIAAAAAAAA_-NqZOFikmCS-sXMsX_XhVVsQoxGBhIWk4UcRda5P_xVvdDBk-v64gLbKUscAngaGatBortiHGYwTnl7TmwFI-NGRqBAlcihCocdjEwnGF98ZVzA9GHDd_FTLGwc7_8pSrBcYvnGFF2tlJ1aqWRloqNUklmSk6pkpRTmGKKko5SSWpwM5ABZibn5pXklQLaRkYGRnok5UKgkscIzBawpOTEnuTQnsSQ1pLIAqNlMRymz2LmkKLMgKDU3s6QkFagqLTGnOBUkHpRaDJRJBgsq-QGNKYIKZObnQbQboIiFJeaUpkLcALTQLRVqh2GtDqajg1OLyjKTUxWSMxKL0lOxu9_Y2MxMz8wE4X7zAXG_cW3sIxam6NhPLAy_WBiaWBm6WBkmsbJztLY8YpRg2cXKE-liauoSqmuoG6VrKCVvaGBgYGpobGqqa5BomZhqkZiia2JpamRpomtoYmpqrnFtxsstn4yNZE8xShmaWxhZWFgamplZmhjrGRuaWoS4RUWkuUdEeTAGsVkCjTEzi7LhYg7xcBJkvJ97z0LzlL0Us6dfkOK3LYfjJ5tustcCyRnC5AI__DbX96tptY-EySexpubpevplbBEtYOxi5BZg9GCMYKxgbGBkXMXIzsVsYGQowLSBkXEH438YYHzFCLIBANJYEGzMAgAA&masterhotelid_tracelogid=100051355-0a9ae8ad-495294-14557&detailFilters=17%7C1%7E17%7E1*19%7C359%7E19%7E359*80%7C0%7C1%7E80%7E0*29%7C1%7E29%7E1%7C2&hotelType=normal&display=exavg&subStamp=767&isCT=true&isFlexible=F&locale=en-IN"
    HOTEL_FILENAME = "Kimpton MAA-LAI BANGKOK by IHG"
    process_single_hotel(url=TARGET_URL, hotel_id=HOTEL_FILENAME)