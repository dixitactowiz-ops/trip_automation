import mysql.connector


def get_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="actowiz",
        database="trip_com"
    )


def create_table():
    conn = get_connection()
    cursor = conn.cursor()

    query = """
    CREATE TABLE IF NOT EXISTS trip_hotel_links (
        id INT AUTO_INCREMENT PRIMARY KEY,
        hotel_id VARCHAR(100) UNIQUE,
        hotel_name TEXT,
        hotel_url TEXT,
        status VARCHAR(20) DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """

    cursor.execute(query)
    conn.commit()
    cursor.close()
    conn.close()

    print("Table created successfully")


def insert_hotel_links(hotel_links):
    if not hotel_links:
        return

    conn = get_connection()
    cursor = conn.cursor()

    query = """
    INSERT IGNORE INTO trip_hotel_links
    (hotel_id, hotel_name, hotel_url)
    VALUES (%s, %s, %s)
    """

    data = []

    for hotel in hotel_links:
        data.append((
            hotel.get("hotel_id"),
            hotel.get("hotel_name"),
            hotel.get("hotel_url")
        ))

    cursor.executemany(query, data)
    conn.commit()

    print("Inserted:", cursor.rowcount)

    cursor.close()
    conn.close()