import pandas as pd
import datetime as dt
import time
import requests as rq
import xml.etree.ElementTree as ET
URL="https://public.justjoin.com/justjoinit/sitemaps/active-jobs.xml"
HEADERS = {"User-Agent": "pl-it-jobs-student-project/0.1 (+https://github.com/qw3rxy/pl_it_job_analysis)"}
NS= {"sitemap": "http://www.sitemaps.org/schemas/sitemap/0.9"}
def get_locs(url:str):
    HEADERS = {"User-Agent": "pl-it-jobs-student-project/0.1 (+https://github.com/qw3rxy/pl_it_job_analysis)"}
    response = rq.get(url, headers=HEADERS, timeout=10)
    response.raise_for_status()
    root = ET.fromstring(response.content)
    locs = root.findall(".//sitemap:loc", NS)
    return [loc.text for loc in locs]





def main():
    parts = get_locs(URL)
    print(parts)

    all_jobs = []
    for part_url in parts:
        jobs = get_locs(part_url)
        all_jobs.extend(jobs)
        time.sleep(1)

    print(f"Found {len(all_jobs)} job URLs")
    pd.DataFrame({"url": all_jobs}).to_csv(f"data/raw/job_urls_{dt.date.today()}.csv", index=False)
if __name__ == "__main__":
    main()