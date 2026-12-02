import os
import re
import time
import random
import pandas as pd
from bs4 import BeautifulSoup
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, WebDriverException
import undetected_chromedriver as uc

filters = [
    {"column": "construction_type", "param": "_a5", "values": {"stone": "1", "panel": "2", "monolith": "3", "brick": "4", "cassette": "5", "wooden": "6"}},
    {"column": "renovation", "param": "_a38", "values": {"old": "1", "partial": "2", "cosmetic": "3", "euro": "4", "designer": "5", "major": "6"}},
    {"column": "new_construction","param": "_a39", "values": {"no": "1", "yes": "2"}},
    {"column": "elevator","param": "_a40", "values": {"no": "2", "yes": "1"}},
    {"column": "furniture", "param": "_a78", "values": {"with": "1", "without": "2", "partial": "3", "by_agreement": "4"}},
]
url = "https://www.list.am/category/60?n=1%2C2%2C3%2C4%2C5%2C6%2C7%2C8%2C9%2C10%2C13%2C11%2C12&crc=1"
base_path, query = url.split("?", 1)

os.makedirs("../data", exist_ok=True)
filters_path = "../data/filters_long.csv"
bad_words = ["captcha", "recaptcha", "cloudflare", "just a moment", "unusual traffic", "are you a robot", "access denied"]

seen_pairs = set()
start_rows = 0
old = pd.DataFrame(columns=["item_id"])  
if os.path.exists(filters_path) and os.path.getsize(filters_path) > 0:
    old = pd.read_csv(filters_path, dtype={"item_id": str})
    for f in filters:
        col = f["column"]
        if col in old.columns:
            for i in old.loc[old[col].notna(), "item_id"]:
                seen_pairs.add((i, col))
    print("already in file:", len(old))
    start_rows = len(old)
filter_rows = []



def save():
    if len(filter_rows) == 0:
        return len(old)
    df = pd.DataFrame(filter_rows, columns=["item_id", "column", "value"])
    new_df = df.pivot(index="item_id", columns="column", values="value")
    result = new_df.combine_first(old.set_index("item_id")).reset_index()
    result.columns.name = None
    result.to_csv(filters_path, index=False, encoding="utf-8-sig")
    return len(result)

def start_driver():
    options = Options()
    options.add_argument("--window-size=1536,816")
    options.page_load_strategy = "eager"
    d = uc.Chrome(options=options)
    d.set_page_load_timeout(30)
    return d


driver = start_driver()

try:
    for f in filters:
        for value_name, code in f["values"].items():

            key = f["column"] + "=" + value_name

            print("=====", key)
            filter_part = "&" + f["param"] + "=" + code

            page = 1
            finished = False

            while True:
                if page > 1000:
                    print("page limit")
                    break

                if page == 1:
                    page_url = base_path + "?" + query + filter_part
                else:
                    page_url = base_path + "/" + str(page) + "?" + query + filter_part

                #open the page in 3 attempts
                cards = []
                for attempt in range(3):
                    try:
                        try:
                            driver.get(page_url)
                        except TimeoutException:
                            print("page", page, ": load timeout, stopping load")
                            try:
                                driver.execute_script("window.stop();")
                            except TimeoutException:
                                pass

                        time.sleep(random.uniform(2, 4))
                        current_path = driver.current_url.split("?")[0].rstrip("/")
                        html_content = driver.page_source

                    except WebDriverException:
                        #If browser was closed or crashed
                        print("page", page, ": browser died, restarting")
                        try:
                            driver.quit()
                        except Exception:
                            pass
                        time.sleep(5)
                        driver = start_driver()
                        continue

                    #THE END:
                    if page > 1 and current_path == base_path.rstrip("/"):
                        print("page", page, ": redirected to the first page - this is the end")
                        finished = True
                        break

                    soup = BeautifulSoup(html_content, "lxml")
                    cards = soup.select("div.category-data-list-grid-card")

                    #if there is a card
                    if len(cards) > 0:
                        break

                    blocked = False
                    for word in bad_words:
                        if word in html_content.lower():
                            blocked = True

                    if blocked:
                        print("page", page, ": looks like captcha")
                        print("Solve the captcha and come back")
                        input("Tap 'Enter'... ")
                    else:
                        print("page", page, ": 0 cards, attempt", attempt + 1, "- waiting")
                        time.sleep(random.uniform(8, 15))

                if finished:
                    break

                if len(cards) == 0:
                    print("page", page, ": no cards after 3 attempts, stop")
                    break

                new_count = 0

                for card in cards:
                    link_tag = card.select_one("a")
                    if link_tag is None:
                        continue
                    match = re.search(r"/item/(\d+)", link_tag["href"])
                    if match is None:
                        continue
                    item_id = match.group(1)

                    pair = (item_id, f["column"])
                    if pair in seen_pairs:
                        continue
                    seen_pairs.add(pair)
                    filter_rows.append({"item_id": item_id, "column": f["column"], "value": value_name})
                    new_count = new_count + 1

                print("page", page, "| cards:", len(cards), "| new rows:", new_count, "| total rows:", len(filter_rows))

                #save
                save()

                page = page + 1
                time.sleep(random.uniform(1, 3))

                #long stop
                if page % 20 == 0:
                    time.sleep(random.uniform(10, 20))

            print("finished:", key)

except KeyboardInterrupt:
    print("stopped by hand")
finally:
    total = save()
    try:
        driver.quit()
    except Exception:
        pass
    print("added in this run:", total - start_rows)