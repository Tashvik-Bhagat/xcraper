#!/usr/bin/env python3
"""
nitter_scraper.py

Simplified Nitter scraper for macOS with interactive CLI input.

CSV columns produced:
S. No., Date, Twitter ID, Tweet Text

Notes:
- The script scrapes Nitter pages using Selenium+ChromeDriver.
- It ignores media links (pic.twitter.com) in the tweet text per request.
- It asks for inputs via CLI: number of accounts, usernames, tweets/account, output filename.
"""

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import csv
import time
import random
import os
import re
import sys
import shutil

# Try to use webdriver_manager if available (convenient on macOS)
try:
    from webdriver_manager.chrome import ChromeDriverManager
    _WDM_AVAILABLE = True
except Exception:
    _WDM_AVAILABLE = False


def find_chromedriver_fallback():
    """Try to find chromedriver in PATH or common macOS locations."""
    candidates = [
        shutil.which("chromedriver"),
        "/usr/local/bin/chromedriver",
        "/opt/homebrew/bin/chromedriver",
        "/usr/bin/chromedriver"
    ]
    for p in candidates:
        if p and os.path.exists(p) and os.access(p, os.X_OK):
            return p
    return None


def setup_driver(headless=False, window_size="1200,800"):
    """Set up and return a Chrome WebDriver instance.
    Will use webdriver_manager if available, otherwise search for chromedriver.
    """
    chrome_options = Options()
    # macOS specific/portable options
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--no-first-run")
    chrome_options.add_argument("--no-default-browser-check")
    chrome_options.add_argument(f"--window-size={window_size}")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--disable-extensions")
    # set a common user-agent
    user_agent = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    chrome_options.add_argument(f"user-agent={user_agent}")

    if headless:
        chrome_options.add_argument("--headless=new")

    # Prefer webdriver_manager if present (auto-downloads matching chromedriver)
    if _WDM_AVAILABLE:
        service = Service(ChromeDriverManager().install())
    else:
        path = find_chromedriver_fallback()
        if not path:
            raise RuntimeError(
                "chromedriver not found. Install it and ensure it's in PATH, or install the Python package 'webdriver-manager' "
                "with 'pip install webdriver-manager' so the script can auto-download the matching driver."
            )
        service = Service(executable_path=path)

    driver = webdriver.Chrome(service=service, options=chrome_options)
    return driver


def process_tweet_content(tweet_element):
    """
    Return tweet text while ignoring media URLs (image attachments).
    The function tries to preserve textual content and remove pic.twitter.com links.
    """
    try:
        content_element = tweet_element.find_element(By.CLASS_NAME, "tweet-content")
        raw_text = content_element.text or ""
        raw_text = raw_text.strip()

        # Remove obvious media URLs (pic.twitter.com...) and trailing short-url placeholders
        processed_text = re.sub(r'https?://pic\.twitter\.com/\S+', '', raw_text)
        # Remove standalone tokens that Nitter sometimes shows for media lines
        processed_text = re.sub(r'\b(Image|Media|View image|Open image)\b', '', processed_text, flags=re.IGNORECASE)
        # Collapse multiple spaces/newlines into single space
        processed_text = re.sub(r'[\r\n]+', ' ', processed_text)
        processed_text = re.sub(r'\s{2,}', ' ', processed_text).strip()

        return processed_text if processed_text else "No textual content"
    except Exception as e:
        # Non-fatal: return placeholder text
        return "Error extracting tweet text"


def scrape_user_tweets(username, max_tweets=50, nitter_instance="https://nitter.net", driver=None):
    """
    Scrape tweets for a single username via a Nitter instance.
    Returns a list of rows with the format: [S.No placeholder, date, username, tweet_text]
    """
    close_driver = False
    if driver is None:
        driver = setup_driver()
        close_driver = True

    profile_url = f"{nitter_instance.rstrip('/')}/{username}"
    print(f"Fetching up to {max_tweets} tweets from @{username} via {nitter_instance} ...")

    try:
        driver.get(profile_url)
        WebDriverWait(driver, 15).until(
            EC.presence_of_all_elements_located((By.CLASS_NAME, "timeline-item"))
        )
    except Exception as e:
        print(f"Error loading profile @{username}: {e}")
        if close_driver:
            driver.quit()
        return []

    tweets_data = []
    tweet_count = 0
    attempts = 0
    max_attempts = 20
    seen = set()

    while tweet_count < max_tweets and attempts < max_attempts:
        try:
            tweets = driver.find_elements(By.CLASS_NAME, "timeline-item")
            if not tweets:
                print(f"No tweets found for @{username}.")
                break

            new_found = False
            for t in tweets:
                # identify tweet (data-tweet-id if available)
                tweet_id = t.get_attribute("data-tweet-id")
                if not tweet_id:
                    # fallback: hash the first 60 chars of content text
                    try:
                        snippet = t.find_element(By.CLASS_NAME, "tweet-content").text[:60]
                    except:
                        snippet = str(time.time())
                    tweet_id = f"content-{hash(snippet)}"

                if tweet_id in seen:
                    continue

                seen.add(tweet_id)
                new_found = True

                text = process_tweet_content(t)

                # date extraction - Nitter often puts date in anchor title attribute
                try:
                    date_elem = t.find_element(By.CLASS_NAME, "tweet-date").find_element(By.TAG_NAME, "a")
                    date_str = date_elem.get_attribute("title") or date_elem.text or "No date found"
                except Exception:
                    date_str = "No date found"

                tweet_count += 1
                print(f"  [{tweet_count}] @{username}: {text[:60]}{'...' if len(text) > 60 else ''}")

                row = [None, date_str, username, text]
                tweets_data.append(row)

                # Immediately stop if we've reached desired amount
                if tweet_count >= max_tweets:
                    break

            # If we've reached the goal, break the outer while loop before any scrolling/clicking
            if tweet_count >= max_tweets:
                break

            if not new_found:
                # No new tweets found on the page — scroll down to try to load more
                attempts += 1
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(random.uniform(1.0, 2.0))
            else:
                # We found new tweets this pass and still need more: scroll and try to click "Load more"
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(random.uniform(1.5, 3.0))
                try:
                    load_more = WebDriverWait(driver, 3).until(
                        EC.element_to_be_clickable((By.XPATH, "//a[contains(text(), 'Load more')]"))
                    )
                    driver.execute_script("arguments[0].scrollIntoView();", load_more)
                    time.sleep(0.4)
                    load_more.click()
                    time.sleep(random.uniform(1.5, 3.0))
                except Exception:
                    # Don't penalize attempts here — the page might simply require more scrolling,
                    # not a missing "Load more" link to be treated as a failure.
                    pass

        except Exception as e:
            print(f"Error while scraping @{username}: {e}")
            attempts += 1
            time.sleep(1.5)

    if close_driver:
        driver.quit()
    print(f"Completed @{username}: retrieved {len(tweets_data)} tweets (target was {max_tweets}).")
    return tweets_data


def scrape_multiple_accounts(usernames, max_tweets_per_account=50, nitter_instance="https://nitter.net"):
    """
    Scrape multiple accounts using one shared driver (more efficient).
    Returns combined list of rows (with S.No placeholder = None).
    """
    all_data = []
    driver = setup_driver()
    try:
        for username in usernames:
            user_rows = scrape_user_tweets(username, max_tweets_per_account, nitter_instance, driver)
            if user_rows:
                all_data.extend(user_rows)
            else:
                print(f"Warning: no data returned for @{username}")
    finally:
        try:
            driver.quit()
        except:
            pass
    return all_data


def save_to_csv(all_data, filename):
    """Write CSV with exactly: S. No., Date, Twitter ID, Tweet Text"""
    if not all_data:
        print("No data to save.")
        return

    # Ensure extension
    if not filename.lower().endswith(".csv"):
        filename = filename + ".csv"

    # Assign S. No.
    for idx, row in enumerate(all_data, start=1):
        row[0] = idx

    with open(filename, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["S. No.", "Date", "Twitter ID", "Tweet Text"])
        writer.writerows(all_data)

    print(f"Saved {len(all_data)} rows to {os.path.abspath(filename)}")


def input_nonnegative_int(prompt, default=None):
    while True:
        try:
            val = input(prompt).strip()
            if val == "" and default is not None:
                return default
            n = int(val)
            if n < 0:
                print("Please enter a non-negative integer.")
                continue
            return n
        except ValueError:
            print("Please enter a valid integer.")


def main():
    print("Nitter Twitter scraper - interactive CLI")
    num_accounts = input_nonnegative_int("Number of accounts to scrape: ")
    if num_accounts == 0:
        print("No accounts requested. Exiting.")
        return

    usernames = []
    for i in range(1, num_accounts + 1):
        u = input(f"Enter Twitter username #{i} (without @): ").strip()
        while not u:
            u = input(f"Username cannot be empty. Re-enter username #{i}: ").strip()
        # strip leading @ if provided
        if u.startswith("@"):
            u = u[1:]
        usernames.append(u)

    max_tweets = input_nonnegative_int("Number of tweets to fetch per account (same for all): ")
    if max_tweets == 0:
        print("Requested 0 tweets per account. Nothing to do. Exiting.")
        return

    out_file = input("Output CSV filename (e.g. tweet_data.csv): ").strip()
    if not out_file:
        out_file = "tweet_data.csv"
    # perform scraping (single Nitter instance; keep simple)
    all_data = scrape_multiple_accounts(usernames, max_tweets, nitter_instance="https://nitter.net")
    if all_data:
        save_to_csv(all_data, out_file)
    else:
        print("No tweets scraped. Exiting.")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("Fatal error:", e)
        sys.exit(1)
