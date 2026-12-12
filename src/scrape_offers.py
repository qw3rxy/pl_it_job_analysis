import json
import re
import time
from pathlib import Path

import pandas as pd
import requests

from get_jobs_url import HEADERS

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
OUTPUT_FILE = RAW_DIR / "offers.jsonl"

# Фокусуємось спершу на твоїй сфері (Data / AI / Python)
TARGET_CATEGORIES = {"data", "analytics", "ai", "python"}

# Для першого тесту ставимо 20. Коли перевіримо — зміниш на None (качати всі)!
MAX_OFFERS = None
SLEEP_SECONDS = 1.2


def get_category_from_url(url: str) -> str:
    """Витягує категорію з кінця URL (відрізаючи 8-символьний hex-хвостик, якщо він є)."""
    clean_url = re.sub(r"-[0-9a-f]{8}$", "", url)
    return clean_url.split("-")[-1]


def extract_offer_data(html: str, url: str) -> dict | None:
    """Витягує структурований об'єкт offer (Next.js) + повний текст опису (JSON-LD)."""
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html, re.DOTALL)
    full_payload = "".join(json.loads(f'"{c}"') for c in chunks)

    idx = full_payload.find('{"offer":{"slug":')
    if idx == -1:
        return None

    obj, _ = json.JSONDecoder().raw_decode(full_payload, idx)
    offer = obj["offer"]
    offer["scraped_url"] = url

    # Додаємо повний текст опису з JSON-LD (бо в offer['body'] буває лише посилання типу '$b7')
    ld_matches = re.findall(
        r'<script type="application/ld\+json"[^>]*>(.*?)</script>', html, re.DOTALL
    )
    for m in ld_matches:
        try:
            ld_data = json.loads(m)
            if isinstance(ld_data, dict) and ld_data.get("@type") == "JobPosting":
                offer["description_html"] = ld_data.get("description", "")
                break
        except json.JSONDecodeError:
            continue

    # Прибираємо непотрібні юридичні поля про GDPR-згоди при подачі резюме
    for noisy_key in ("informationClause", "futureConsent", "customConsent"):
        offer.pop(noisy_key, None)

    return offer


def load_already_scraped_urls(filepath: Path) -> set[str]:
    """Читає вже скачані URL з offers.jsonl, щоб продовжувати після зупинки."""
    if not filepath.exists():
        return set()

    seen = set()
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                record = json.loads(line)
                seen.add(record["scraped_url"])
    return seen


def get_latest_urls_csv() -> Path:
    """Знаходить найсвіжіший файл job_urls_YYYY-MM-DD.csv у data/raw/."""
    csv_files = sorted(RAW_DIR.glob("job_urls_*.csv"))
    if not csv_files:
        raise FileNotFoundError("Не знайдено жодного job_urls_*.csv! Спочатку запусти get_jobs_url.py")
    return csv_files[-1]


def main():
    urls_csv = get_latest_urls_csv()
    df = pd.read_csv(urls_csv)
    df["category"] = df["url"].apply(get_category_from_url)

    # Фільтруємо тільки цільові категорії
    target_df = df[df["category"].isin(TARGET_CATEGORIES)].copy()
    print(f"Усього URL у файлі: {len(df)} | У категоріях {TARGET_CATEGORIES}: {len(target_df)}")

    # Відкидаємо ті, що вже скачані раніше
    seen_urls = load_already_scraped_urls(OUTPUT_FILE)
    todo_urls = [u for u in target_df["url"] if u not in seen_urls]
    print(f"Вже скачано: {len(seen_urls)} | Залишилось скачати: {len(todo_urls)}")

    if MAX_OFFERS is not None:
        todo_urls = todo_urls[:MAX_OFFERS]
        print(f"Тестовий режим: качаємо перші {len(todo_urls)} вакансій...")

    # Session перевикористовує одне TCP-з'єднання (швидше і ввічливіше до сервера)
    session = requests.Session()
    session.headers.update(HEADERS)

    saved_count = 0
    with open(OUTPUT_FILE, "a", encoding="utf-8") as out_f:
        for i, url in enumerate(todo_urls, start=1):
            try:
                resp = session.get(url, timeout=15)
                if resp.status_code == 404:
                    print(f"[{i}/{len(todo_urls)}] 404 (вже закрита): {url}")
                    continue
                resp.raise_for_status()

                offer = extract_offer_data(resp.text, url)
                if offer is None:
                    print(f"[{i}/{len(todo_urls)}] Не знайдено JSON на сторінці: {url}")
                    continue

                out_f.write(json.dumps(offer, ensure_ascii=False) + "\n")
                out_f.flush()  # Одразу скидаємо рядок на диск
                saved_count += 1

                print(f"[{i}/{len(todo_urls)}] OK: {offer.get('title')} ({offer.get('city')})")

            except Exception as e:
                print(f"[{i}/{len(todo_urls)}] Помилка на {url}: {e}")

            time.sleep(SLEEP_SECONDS)

    print(f"Готово! Додано нових вакансій: {saved_count}. Файл: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()