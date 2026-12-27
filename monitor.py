import json
import os
import urllib.request
import urllib.error
from pathlib import Path

API_URL = (
    "https://www.zara.com/api/storefront/1/stores/11725/"
    "products/id/598011698/availability"
)

NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "")
STATE_FILE = Path("state.json")

AVAILABLE_VALUES = {
    "in_stock",
    "instock",
    "available",
    "in-stock",
    "available_online",
    "in_stock_online",
    "true",
}

UNAVAILABLE_VALUES = {
    "out_of_stock",
    "outofstock",
    "unavailable",
    "out-of-stock",
    "false",
}


def get_data():
    request = urllib.request.Request(
        API_URL,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json",
            "Accept-Language": "pl-PL,pl;q=0.9",
        },
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def find_availability(data):
    found_available = False
    found_unavailable = False

    def scan(obj):
        nonlocal found_available, found_unavailable

        if isinstance(obj, dict):
            for key, value in obj.items():
                key_lower = str(key).lower()

                if key_lower in {
                    "availability",
                    "status",
                    "stockstatus",
                    "instock",
                    "available",
                }:
                    if isinstance(value, bool):
                        found_available |= value
                        found_unavailable |= not value

                    elif isinstance(value, str):
                        status = value.lower().strip().replace(" ", "_")

                        if status in AVAILABLE_VALUES:
                            found_available = True
                        elif status in UNAVAILABLE_VALUES:
                            found_unavailable = True

                scan(value)

        elif isinstance(obj, list):
            for item in obj:
                scan(item)

    scan(data)

    if found_available:
        return "available"

    if found_unavailable:
        return "unavailable"

    return "unknown"


def send_notification():
    if not NTFY_TOPIC:
        raise RuntimeError("Brak zmiennej NTFY_TOPIC w GitHub Secrets")

    url = f"https://ntfy.sh/{NTFY_TOPIC}"

    request = urllib.request.Request(
        url,
        data=(
            "Płaszcz Zara jest dostępny! Sprawdź produkt na stronie."
        ).encode("utf-8"),
        headers={
            "Title": "ZARA – produkt dostępny!",
            "Priority": "high",
            "Click": (
                "https://www.zara.com/pl/pl/"
                "d%C5%82ugi-p%C5%82aszcz-z-we%C5%82na-p02846107.html"
            ),
        },
        method="POST",
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        print("Powiadomienie wysłane:", response.status)


def main():
    print("Sprawdzam dostępność produktu Zara...")

    data = get_data()
    status = find_availability(data)

    print("Wykryty status:", status)

    if status == "unknown":
        raise RuntimeError(
            "Nie rozpoznano formatu odpowiedzi API. "
            "Nie wysyłam fałszywego powiadomienia."
        )

    previous_status = "unknown"

    if STATE_FILE.exists():
        previous_status = json.loads(
            STATE_FILE.read_text(encoding="utf-8")
        ).get("status", "unknown")

    if status == "available" and previous_status != "available":
        send_notification()

    STATE_FILE.write_text(
        json.dumps({"status": status}),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
