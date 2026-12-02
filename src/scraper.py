import os
import re
import time
from datetime import date
import random
import pandas as pd
from bs4 import BeautifulSoup
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, WebDriverException
import undetected_chromedriver as uc


url = "https://www.list.am/category/60?n=1%2C2%2C3%2C4%2C5%2C6%2C7%2C8%2C9%2C10%2C13%2C11%2C12&crc=1&center=39.7242295%2C45.040221&zoom=8.3"
base_path, query = url.split("?", 1)
os.makedirs("../data", exist_ok=True)
csv_path = "../data/apartments.csv"
scraped_at = date.today().isoformat()   # например "2026-11-29"
print("scraping date:", scraped_at)
bad_words = ["captcha", "recaptcha", "cloudflare", "just a moment", "unusual traffic", "are you a robot", "access denied"]
rows = []
seen_ids = set()
start_rows = 0

#if file already exists continue scraping from it
if os.path.exists(csv_path) and os.path.getsize(csv_path) > 0:
    old = pd.read_csv(csv_path, dtype={"item_id": str})
    rows = old.to_dict("records")
    seen_ids = set(old["item_id"])
    print("already in file:", len(seen_ids))
    start_rows = len(rows)


def start_driver():
    options = Options()
    options.add_argument("--window-size=1536,816")
    options.page_load_strategy = "eager"      
    d = uc.Chrome(options=options)            
    d.set_page_load_timeout(30)
    return d


driver = start_driver()

try:
    page = 1
    finished = False

    while True:
        if page > 1000:
            print("page limit")
            break

        if page == 1:
            page_url = url
        else:
            page_url = base_path + "/" + str(page) + "?" + query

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
            # link and id
            link_tag = card.select_one("a")
            if link_tag is None:
                continue
            match = re.search(r"/item/(\d+)", link_tag["href"])
            if match is None:
                continue
            item_id = match.group(1)

            #no dublicates
            if item_id in seen_ids:
                continue

            #price and currency
            currency = None
            price = None
            currency_tag = card.select_one("span.category-data-list-card__currency")
            amount_tag = card.select_one("span.category-data-list-card__amount")
            if currency_tag is not None:
                currency = currency_tag.get_text(strip=True)
            if amount_tag is not None:
                price_text = amount_tag.get_text(strip=True)
                if currency:
                    price_text = price_text.replace(currency, "")
                try:
                    price = int(price_text.replace(",", "").strip())
                except ValueError:
                    price = None

            #params: rooms, area, floor, total_floors
            params_tag = card.select_one("div.at:not(.category-data-list-card__location)")
            numbers = []
            if params_tag is not None:
                numbers = re.findall(r"\d+", params_tag.get_text(strip=True))

            rooms = None
            area = None
            floor = None
            total_floors = None
            if len(numbers) > 0:
                rooms = int(numbers[0])
            if len(numbers) > 1:
                area = int(numbers[1])
            if len(numbers) > 2:
                floor = int(numbers[2])
            if len(numbers) > 3:
                total_floors = int(numbers[3])

            #district, seller_type, title
            district = None
            seller_type = None
            title = None
            loc_tag = card.select_one("div.category-data-list-card__location")
            seller_tag = card.select_one("span.ge4")
            title_tag = card.select_one("div.l")
            if loc_tag is not None:
                district = loc_tag.get_text(strip=True)
            if seller_tag is not None:
                seller_type = seller_tag.get_text(strip=True)
            if title_tag is not None:
                title = title_tag.get_text(strip=True)

            seen_ids.add(item_id)
            new_count = new_count + 1
            rows.append({
                "item_id": item_id,
                "price": price,
                "currency": currency,
                "rooms": rooms,
                "area": area,
                "floor": floor,
                "total_floors": total_floors,
                "district": district,
                "seller_type": seller_type,
                "title": title,
                "url": "https://www.list.am/item/" + item_id,
                "page": page,
                "scraped_at": scraped_at,
            })

        print("page", page, "| cards:", len(cards), "| new in csv:", new_count, "| total:", len(rows))

        #save
        pd.DataFrame(rows).to_csv(csv_path, index=False, encoding="utf-8-sig")

        page = page + 1
        time.sleep(random.uniform(1, 3))

        #long stop
        if page % 20 == 0:
            time.sleep(random.uniform(10, 20))

except KeyboardInterrupt:
    print("stopped by hand")
finally:
    if len(rows) > 0:
        pd.DataFrame(rows).to_csv(csv_path, index=False, encoding="utf-8-sig")
    try:
        driver.quit()
    except Exception:
        pass
    print("done, rows:", len(rows))
    print("added in this run:", len(rows) - start_rows)