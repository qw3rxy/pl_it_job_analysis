import json
import re
from urllib import response

import pandas as pd
import requests as rq
from get_jobs_url import HEADERS

def extract_offer_from_html(html: str) -> dict | None:
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html, re.DOTALL)
    full_payload = "".join(json.loads(f'"{c}"') for c in chunks)

    marker = '{"offer":{"slug":'
    idx = full_payload.find(marker)
    if idx == -1:
        return None

    obj, _ = json.JSONDecoder().raw_decode(full_payload, idx)
    return obj["offer"]
data1=open("data/raw/sample_page.html", "r", encoding="utf-8").read()
offer = extract_offer_from_html(data1)
print(offer.keys())
