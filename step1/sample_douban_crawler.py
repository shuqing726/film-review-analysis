"""
Douban Movie Comment Crawler for 4 Target Animated Movies:
- 牛来 (38581618)
- 哪吒之魔童闹海 (34780991)
- 长安三万里 (36035676)
- 浪浪山小妖怪 (36438475)

Features:
- Automatic PoW challenge bypass for sec.douban.com
- Extracts structured fields: movie_id, movie_name, comment_id, author, rating, votes, time, content
- Exports to JSON and CSV formats in step1/sample_data/
"""

import os
import json
import csv
import time
import hashlib
import re
import requests
from bs4 import BeautifulSoup

TARGET_MOVIES = [
    {"id": "38581618", "name": "牛来"},
    {"id": "34780991", "name": "哪吒之魔童闹海"},
    {"id": "36035676", "name": "长安三万里"},
    {"id": "36438475", "name": "浪浪山小妖怪"},
]

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sample_data")
os.makedirs(OUTPUT_DIR, exist_ok=True)

class DoubanCrawler:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        })

    def fetch_with_pow(self, url, referer="https://movie.douban.com/"):
        self.session.headers["Referer"] = referer
        resp = self.session.get(url, timeout=15)
        
        # Check for Douban Proof-of-Work anti-bot challenge
        if "sec.douban.com" in resp.url or '<form name="sec"' in resp.text:
            print(f"[Douban PoW] Challenge detected on {url}. Solving SHA-512 puzzle...")
            tok = re.search(r'id="tok" name="tok" value="([^"]+)"', resp.text).group(1)
            cha = re.search(r'id="cha" name="cha" value="([^"]+)"', resp.text).group(1)
            red = re.search(r'id="red" name="red" value="([^"]+)"', resp.text).group(1)
            
            nonce = 0
            while True:
                nonce += 1
                if hashlib.sha512(f"{cha}{nonce}".encode("utf-8")).hexdigest().startswith("0000"):
                    break
            
            self.session.headers["Referer"] = resp.url
            resp = self.session.post("https://sec.douban.com/c", data={
                "tok": tok,
                "cha": cha,
                "sol": str(nonce),
                "red": red
            }, timeout=15)
            print("[Douban PoW] Challenge solved successfully.")
        return resp

    def parse_comments(self, html, movie_id, movie_name):
        soup = BeautifulSoup(html, "html.parser")
        items = soup.find_all("div", class_="comment-item")
        parsed = []
        for item in items:
            cid = item.get("data-cid") or item.get("id", "").replace("comment-", "")
            
            info_tag = item.find("span", class_="comment-info")
            author = "匿名用户"
            user_url = ""
            if info_tag:
                a_tag = info_tag.find("a")
                if a_tag:
                    author = a_tag.text.strip()
                    user_url = a_tag.get("href", "")
            
            # Star rating
            rating = None
            rating_span = item.find("span", class_=lambda c: c and "allstar" in c)
            if rating_span:
                for cls in rating_span.get("class", []):
                    if cls.startswith("allstar") and cls[7:].isdigit():
                        rating = int(cls[7:]) // 10
                        break
            
            # Comment time
            time_span = item.find("span", class_="comment-time")
            comment_time = time_span.text.strip() if time_span else ""
            
            # Votes
            votes_span = item.find("span", class_="votes")
            votes = int(votes_span.text.strip()) if votes_span and votes_span.text.strip().isdigit() else 0
            
            # Content
            short_span = item.find("span", class_="short")
            content = short_span.text.strip() if short_span else ""
            
            if content:
                parsed.append({
                    "movie_id": movie_id,
                    "movie_name": movie_name,
                    "comment_id": cid,
                    "author": author,
                    "user_url": user_url,
                    "rating": rating,
                    "votes": votes,
                    "comment_time": comment_time,
                    "content": content
                })
        return parsed

    def crawl_movie(self, movie_id, movie_name, max_pages=2):
        all_comments = []
        print(f"\n>>> Crawling [{movie_name}] (ID: {movie_id}) ...")
        for page in range(max_pages):
            start = page * 20
            url = f"https://movie.douban.com/subject/{movie_id}/comments?start={start}&limit=20&status=P&sort=new_score"
            resp = self.fetch_with_pow(url, referer=f"https://movie.douban.com/subject/{movie_id}/")
            if resp.status_code != 200:
                print(f"Failed to fetch page {page+1}, status: {resp.status_code}")
                break
            page_comments = self.parse_comments(resp.content, movie_id, movie_name)
            print(f"  Page {page+1}: got {len(page_comments)} comments.")
            all_comments.extend(page_comments)
            time.sleep(1.5)
        return all_comments

def main():
    crawler = DoubanCrawler()
    total_data = {}
    all_flat_comments = []
    
    for m in TARGET_MOVIES:
        comments = crawler.crawl_movie(m["id"], m["name"], max_pages=2)
        total_data[m["name"]] = {
            "movie_id": m["id"],
            "movie_name": m["name"],
            "count": len(comments),
            "comments": comments
        }
        all_flat_comments.extend(comments)

    # Save to JSON
    json_path = os.path.join(OUTPUT_DIR, "douban_4movies_comments_sample.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(total_data, f, ensure_ascii=False, indent=2)
    print(f"\n[OK] Saved Douban comments to JSON: {json_path}")

    # Save to CSV
    csv_path = os.path.join(OUTPUT_DIR, "douban_4movies_comments_sample.csv")
    if all_flat_comments:
        keys = list(all_flat_comments[0].keys())
        with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(all_flat_comments)
        print(f"[OK] Saved Douban comments to CSV: {csv_path}")

if __name__ == "__main__":
    main()
