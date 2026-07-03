import json

def parse_hotel_links(response_body):
    if isinstance(response_body, str):
        response_body = json.loads(response_body)

    results = []

    hotel_list = response_body.get("data", {}).get("hotelList", [])

    for hotel in hotel_list:
        hotel_info = hotel.get("hotelInfo", {})
        summary = hotel_info.get("summary", {})
        name_info = hotel_info.get("nameInfo", {})

        hotel_id = summary.get("hotelId")
        hotel_name = name_info.get("name")

        if not hotel_id:
            continue

        results.append({
            "hotel_id": hotel_id,
            "hotel_name": hotel_name,
            "hotel_url": f"https://in.trip.com/hotels/detail/?hotelId={hotel_id}"
        })

    return results

def save_json(data, filename="hotel_links.json"):
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

    print(f"Saved: {filename}")