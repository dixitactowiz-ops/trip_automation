from DrissionPage import Chromium
from DrissionPage.common import Keys
from parser import parse_hotel_links, save_json
from db import create_table, insert_hotel_links
create_table()

all_hotels = {}

browser = Chromium()
tab = browser.latest_tab

tab.get("https://in.trip.com/")
tab.wait(5)

destination = tab.ele('xpath://input[@id="destinationInput"]')
destination.click()
destination.clear()
destination.input("Goa")
tab.wait(2)
destination.input(Keys.ENTER)
tab.wait(2)

checkin = tab.ele('xpath://input[@id="checkInInput"]')
checkin.click()
tab.wait(2)

tab.ele('xpath://*[contains(@aria-label,"Friday, July 10, 2026")]').click()
tab.wait(1)

tab.ele('xpath://*[contains(@aria-label,"Wednesday, July 15, 2026")]').click()
tab.wait(1)

# start listen before search
tab.listen.start()

search_btn = tab.ele('xpath://button[.//span[normalize-space()="Search"]]')
search_btn.click()

tab.wait(10)
tab = browser.latest_tab


last_count = 0
same_count_repeat = 0

# all_hotels = {}

previous_count = 0
no_new_count = 0

while True:

    # Scroll
    tab.scroll.to_bottom()
    tab.wait(3)

    # Read packets after scroll
    got_new_packet = False

    while True:
        packet = tab.listen.wait(timeout=2)

        if not packet:
            break

        if "fetchHotelList" in packet.url or "fetchDynamicRefreshList" in packet.url:
            got_new_packet = True

            hotel_links = parse_hotel_links(packet.response.body)

            for hotel in hotel_links:
                all_hotels[hotel["hotel_id"]] = hotel

    print("Collected:", len(all_hotels))

    # No new hotels?
    if len(all_hotels) == previous_count:
        no_new_count += 1
    else:
        previous_count = len(all_hotels)
        no_new_count = 0

    # Stop after 3 consecutive scrolls with no new hotels
    if no_new_count >= 3:
        print("No new hotels found. Stopping.")
        break
final_hotels = list(all_hotels.values())
save_json(final_hotels, "hotel_links1.json")
insert_hotel_links(final_hotels)

print("Final hotels:", len(all_hotels))