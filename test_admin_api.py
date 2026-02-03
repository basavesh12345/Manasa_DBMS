import requests
import json

BASE_URL = "http://127.0.0.1:8000"

def test_room_change():
    url = f"{BASE_URL}/admin/room-seating-change"
    payload = {
        "exam_date": "2025-10-25",
        "exam_slot": "09:30-11:30",
        "prev_room_number": "IS101",
        "new_room_number": "IS102"
    }
    
    print(f"Testing POST {url} with payload: {payload}")
    try:
        response = requests.post(url, json=payload)
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_room_change()
