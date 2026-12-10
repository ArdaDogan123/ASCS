import json
import os
import sys
from html.parser import HTMLParser
from pathlib import Path
from curl_cffi import requests

URL = ("https://asics.com"
       "p/1203A471-001.html?size=7.5&width=Standard")
MATEN = [m.strip() for m in (os.getenv("MATEN") or "40.5").split(",")]
TOPIC = os.getenv("NTFY_TOPIC", "")
STATE = Path("state-asics.json")
HERHAAL = 6


class Knoppen(HTMLParser):
    def __init__(self):
        super().__init__()
        self.result = {}

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        maat = a.get("productdata-sizevalue", "").replace(",", ".")
        flag = a.get("data-instock", "").lower()
        if tag == "button" and maat and flag in ("true", "false"):
            if self.result.get(maat) != "vrij":
                self.result[maat] = "vrij" if flag == "true" else "uitverkocht"


def lees_maten(html):
    p = Knoppen()
    p.feed(html)
    return p.result


def meld(titel, tekst, prioriteit=5):
    if not TOPIC:
        sys.exit("NTFY_TOPIC ontbreekt: voeg het toe als secret.")
    requests.post(
        "https://ntfy.sh",
        json={
            "topic": TOPIC,
            "title": titel,
            "message": tekst,
            "priority": prioriteit,
            "tags": ["rotating_light", "athletic_shoe"],
            "click": URL,
        },
        timeout=30,
    )


def main():
    if os.getenv("TEST") == "true":
        meld("TEST ASICS", "De melding vanaf Hostless werkt.")
        print("Testmelding verstuurd.")

    oud = json.loads(STATE.read_text()) if STATE.exists() else {}
    nieuw = dict(oud)
    try:
        resp = requests.get(
            URL,
            impersonate="chrome",
            headers={"Accept-Language": "nl-BE,nl;q=0.9"},
            timeout=30,
        )
        resp.raise_for_status()
        maten = lees_maten(resp.text)
        ontbreekt = [m for m in MATEN if m not in maten]
        if ontbreekt:
            raise RuntimeError(f"maat niet gevonden: {ontbreekt}")
    except Exception as fout:
        n = min(oud.get("fouten", 0) + 1, 4)
        nieuw["fouten"] = n
        STATE.write_text(json.dumps(nieuw))
        print(f"Controle mislukt: {fout}")
        if n == 3:
            meld("ASICS-check werkt niet", f"3x mislukt: {fout}", 3)
        sys.exit(1)

    nieuw["fouten"] = 0
    for m in MATEN:
        print(f"{m}: {maten[m]}")
        if maten[m] == "vrij":
            keer = oud.get(m, 0)
            if keer < HERHAAL:
                meld(f"MAAT {m} VRIJ!", "ASICS Gel-Quantum 360 VIII Utility. Bestel snel!")
                nieuw[m] = keer + 1
        else:
            nieuw[m] = 0
    STATE.write_text(json.dumps(nieuw))


if __name__ == "__main__":
    main()
