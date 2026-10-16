#!/usr/bin/env python3
"""
豆瓣电影影评爬虫 (Douban Movie Review Crawler) - Step 2
按热度抓取指定电影的短评与长评，合计目标 2000 条并存为 JSON 文件。
支持命令行指定单部电影独立执行，遵循“一次只爬取一个电影，一个平台的内容”。
"""

import os
import sys
import json
import time
import random
import re
import hashlib
import argparse
from datetime import datetime
import requests
from bs4 import BeautifulSoup

# 四部目标电影元数据字典
TARGET_MOVIES = {
    "牛来": {"id": "38581618", "name": "牛来"},
    "哪吒之魔童闹海": {"id": "34780991", "name": "哪吒之魔童闹海"},
    "长安三万里": {"id": "36035676", "name": "长安三万里"},
    "浪浪山小妖怪": {"id": "36438475", "name": "浪浪山小妖怪"},
}

# 辅助ID映射
ID_TO_NAME = {v["id"]: k for k, v in TARGET_MOVIES.items()}

DEFAULT_OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "douban")


def load_douban_cookie():
    """读取项目根目录 .env 文件中的豆瓣登录 Cookie，支持多种格式"""
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if not os.path.exists(env_path):
        print(f"[Warn] 未找到 {env_path}，将以游客身份尝试抓取")
        return ""
    
    with open(env_path, "r", encoding="utf-8") as f:
        content = f.read().strip()

    # 格式1：标准 DOUBAN_COOKIE="xxx"
    for line in content.splitlines():
        line = line.strip()
        if line.startswith("DOUBAN_COOKIE="):
            cookie_val = line.split("=", 1)[1].strip(" \"'")
            return cookie_val

    # 格式2：直接粘贴的 Cookie 字符串（包含 bid= 或 dbcl2=）
    if "bid=" in content or "dbcl2=" in content:
        return content.strip()

    return ""


class DoubanCrawler:
    def __init__(self, cookie: str = ""):
        self.session = requests.Session()
        self.cookie = cookie
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Connection": "keep-alive",
        }
        if self.cookie:
            self.headers["Cookie"] = self.cookie
        self.session.headers.update(self.headers)

    def fetch_with_pow(self, url: str, referer: str = "https://movie.douban.com/"):
        """带豆瓣 PoW (SHA-512) 挑战绕过的安全 GET 请求"""
        self.session.headers["Referer"] = referer
        try:
            resp = self.session.get(url, timeout=15)
        except Exception as e:
            print(f"[Error] 请求异常 {url}: {e}")
            return None

        # 检查是否跳往 sec.douban.com 算力防爬页
        if resp.status_code == 200 and ("sec.douban.com" in resp.url or '<form name="sec"' in resp.text):
            print(f"[Douban PoW] 检测到算力挑战页: {url}，正在求解 SHA-512 难题...")
            try:
                tok_m = re.search(r'id="tok" name="tok" value="([^"]+)"', resp.text)
                cha_m = re.search(r'id="cha" name="cha" value="([^"]+)"', resp.text)
                red_m = re.search(r'id="red" name="red" value="([^"]+)"', resp.text)
                if tok_m and cha_m and red_m:
                    tok = tok_m.group(1)
                    cha = cha_m.group(1)
                    red = red_m.group(1)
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
                    print("[Douban PoW] 算力挑战成功破解并自动通行。")
            except Exception as e:
                print(f"[Douban PoW Error] 破解失败: {e}")
        return resp

    def parse_short_comments(self, html: str, movie_id: str, movie_name: str):
        """解析短评列表页"""
        soup = BeautifulSoup(html, "html.parser")
        items = soup.find_all("div", class_="comment-item")
        parsed = []
        for item in items:
            cid = item.get("data-cid") or item.get("id", "").replace("comment-", "")
            if not cid:
                continue

            info_tag = item.find("span", class_="comment-info")
            author = "匿名用户"
            user_url = ""
            if info_tag:
                a_tag = info_tag.find("a")
                if a_tag:
                    author = a_tag.text.strip()
                    user_url = a_tag.get("href", "")

            # 星级打分
            rating = None
            rating_span = item.find("span", class_=lambda c: c and "allstar" in c)
            if rating_span:
                for cls in rating_span.get("class", []):
                    if cls.startswith("allstar") and cls[7:].isdigit():
                        rating = int(cls[7:]) // 10
                        break

            # 评论时间
            time_span = item.find("span", class_="comment-time")
            comment_time = time_span.text.strip() if time_span else ""

            # 有用赞同数
            votes_span = item.find("span", class_="votes")
            votes = int(votes_span.text.strip()) if votes_span and votes_span.text.strip().isdigit() else 0

            # 短评内容
            short_span = item.find("span", class_="short")
            content = short_span.text.strip() if short_span else ""

            if content:
                parsed.append({
                    "comment_type": "short_comment",
                    "comment_id": str(cid),
                    "movie_id": movie_id,
                    "movie_name": movie_name,
                    "title": "",
                    "author": author,
                    "user_url": user_url,
                    "rating": rating,
                    "votes": votes,
                    "comment_time": comment_time,
                    "content": content,
                    "url": f"https://movie.douban.com/subject/{movie_id}/comments#c-{cid}"
                })
        return parsed

    def parse_long_reviews(self, html: str, movie_id: str, movie_name: str):
        """解析长篇影评列表页"""
        soup = BeautifulSoup(html, "html.parser")
        items = soup.find_all("div", class_="review-item")
        parsed = []
        for item in items:
            title_tag = item.find("h2")
            title = ""
            review_url = ""
            rid = item.get("data-cid")
            if title_tag:
                a_tag = title_tag.find("a")
                if a_tag:
                    title = a_tag.text.strip()
                    review_url = a_tag.get("href", "")
                    if not rid:
                        m = re.search(r"/review/(\d+)/", review_url)
                        if m:
                            rid = m.group(1)

            if not rid:
                continue

            author_tag = item.find("a", class_="name")
            author = author_tag.text.strip() if author_tag else "匿名用户"
            user_url = author_tag.get("href", "") if author_tag else ""

            # 评分
            rating = None
            rating_span = item.find("span", class_=lambda c: c and "allstar" in c)
            if rating_span:
                for cls in rating_span.get("class", []):
                    if cls.startswith("allstar") and cls[7:].isdigit():
                        rating = int(cls[7:]) // 10
                        break

            # 评论时间
            time_span = item.find("span", class_="main-meta")
            review_time = time_span.text.strip() if time_span else ""

            # 影评摘要内容
            short_div = item.find("div", class_="short-content")
            content = ""
            if short_div:
                content = short_div.text.strip().replace("这篇影评可能有剧透", "").strip()
                if content.endswith("(展开)"):
                    content = content[:-4].strip()

            # 点赞数 (有用数)
            votes = 0
            action_div = item.find("div", class_="action")
            if action_div:
                up_btn = action_div.find("a", class_="action-btn up")
                if up_btn:
                    digits = "".join(filter(str.isdigit, up_btn.text.strip()))
                    if digits:
                        votes = int(digits)

            if content or title:
                parsed.append({
                    "comment_type": "long_review",
                    "comment_id": str(rid),
                    "movie_id": movie_id,
                    "movie_name": movie_name,
                    "title": title,
                    "author": author,
                    "user_url": user_url,
                    "rating": rating,
                    "votes": votes,
                    "comment_time": review_time,
                    "content": content,
                    "url": review_url or f"https://movie.douban.com/review/{rid}/"
                })
        return parsed

    def crawl_movie(self, movie_name: str, movie_id: str, target_count: int = 2000, output_dir: str = DEFAULT_OUTPUT_DIR):
        """一次只爬取一个电影的短评与长评，按热度排序，合计抓取 target_count 条"""
        print(f"\n=======================================================")
        print(f"🎬 开始爬取豆瓣电影: 《{movie_name}》 (ID: {movie_id})")
        print(f"🎯 目标采集数量: {target_count} 条 (短评 + 长评按热度合并)")
        print(f"=======================================================")

        os.makedirs(output_dir, exist_ok=True)
        seen_ids = set()
        all_comments = []
        short_count = 0
        long_count = 0

        # -----------------------------
        # 第一阶段：按热度采集短评 (Short Comments)
        # -----------------------------
        print("\n[Phase 1] 开始按热度抓取豆瓣短评 (sort=new_score)...")
        short_start = 0
        empty_page_count = 0
        while len(all_comments) < target_count and empty_page_count < 2:
            url = f"https://movie.douban.com/subject/{movie_id}/comments?start={short_start}&limit=20&status=P&sort=new_score"
            resp = self.fetch_with_pow(url, referer=f"https://movie.douban.com/subject/{movie_id}/")
            if not resp or resp.status_code != 200:
                print(f"  [短评] 到达分页边界或响应非200 (状态码: {getattr(resp, 'status_code', 'None')})，结束当前短评维度。")
                break

            items = self.parse_short_comments(resp.text, movie_id, movie_name)
            new_items = [it for it in items if it["comment_id"] not in seen_ids]
            for it in new_items:
                seen_ids.add(it["comment_id"])
                all_comments.append(it)
                short_count += 1
                if len(all_comments) >= target_count:
                    break

            print(f"  [短评 start={short_start:4d}] 抓到 {len(items)} 条 (新增 {len(new_items)} 条) | 累计总数: {len(all_comments)}/{target_count}")

            if len(items) == 0 or len(new_items) == 0:
                empty_page_count += 1
            else:
                empty_page_count = 0

            short_start += 20
            time.sleep(random.uniform(1.2, 1.8))

        # -----------------------------
        # 第二阶段：按热度采集长评 (Long Reviews)
        # -----------------------------
        if len(all_comments) < target_count:
            remaining = target_count - len(all_comments)
            print(f"\n[Phase 2] 短评采集完毕 (已采 {short_count} 条)，继续按热度抓取深度长评 (目标补足 {remaining} 条)...")
            review_start = 0
            empty_review_count = 0
            while len(all_comments) < target_count and empty_review_count < 2:
                url = f"https://movie.douban.com/subject/{movie_id}/reviews?sort=hotest&start={review_start}"
                resp = self.fetch_with_pow(url, referer=f"https://movie.douban.com/subject/{movie_id}/")
                if not resp or resp.status_code != 200:
                    print(f"  [长评] 到达长评尾页或响应异常 (状态码: {getattr(resp, 'status_code', 'None')})，结束长评抓取。")
                    break

                items = self.parse_long_reviews(resp.text, movie_id, movie_name)
                new_items = [it for it in items if it["comment_id"] not in seen_ids]
                for it in new_items:
                    seen_ids.add(it["comment_id"])
                    all_comments.append(it)
                    long_count += 1
                    if len(all_comments) >= target_count:
                        break

                print(f"  [长评 start={review_start:4d}] 抓到 {len(items)} 条 (新增 {len(new_items)} 条) | 累计总数: {len(all_comments)}/{target_count}")

                if len(items) == 0 or len(new_items) == 0:
                    empty_review_count += 1
                else:
                    empty_review_count = 0

                review_start += 20
                time.sleep(random.uniform(1.2, 1.8))

        # -----------------------------
        # 保存结构化 JSON 结果
        # -----------------------------
        result_data = {
            "platform": "douban",
            "movie_name": movie_name,
            "movie_id": movie_id,
            "target_count": target_count,
            "crawled_count": len(all_comments),
            "short_comments_count": short_count,
            "long_reviews_count": long_count,
            "crawled_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "comments": all_comments
        }

        output_filename = f"douban_{movie_name}.json"
        output_filepath = os.path.join(output_dir, output_filename)
        with open(output_filepath, "w", encoding="utf-8") as f:
            json.dump(result_data, f, ensure_ascii=False, indent=2)

        # 同时提供细分子文件存储（短评子集与长评子集，便于轻量读取）
        short_comments = [c for c in all_comments if c["comment_type"] == "short_comment"]
        long_reviews = [c for c in all_comments if c["comment_type"] == "long_review"]
        
        short_filepath = os.path.join(output_dir, f"douban_{movie_name}_short.json")
        with open(short_filepath, "w", encoding="utf-8") as f:
            json.dump({
                "platform": "douban",
                "movie_name": movie_name,
                "movie_id": movie_id,
                "comment_type": "short_comment",
                "count": len(short_comments),
                "comments": short_comments
            }, f, ensure_ascii=False, indent=2)

        reviews_filepath = os.path.join(output_dir, f"douban_{movie_name}_reviews.json")
        with open(reviews_filepath, "w", encoding="utf-8") as f:
            json.dump({
                "platform": "douban",
                "movie_name": movie_name,
                "movie_id": movie_id,
                "comment_type": "long_review",
                "count": len(long_reviews),
                "comments": long_reviews
            }, f, ensure_ascii=False, indent=2)

        file_size_kb = os.path.getsize(output_filepath) / 1024
        print(f"\n✅ 《{movie_name}》抓取完成！")
        print(f"   - 短评数量: {short_count} (保存于 {os.path.basename(short_filepath)})")
        print(f"   - 长评数量: {long_count} (保存于 {os.path.basename(reviews_filepath)})")
        print(f"   - 合计条数: {len(all_comments)}")
        print(f"   - 汇总主文件: {output_filepath} ({file_size_kb:.1f} KB)")
        return output_filepath


def main():
    parser = argparse.ArgumentParser(description="豆瓣单部电影影评爬虫 (Step 2)")
    parser.add_argument("--movie", type=str, required=True, help="电影名称或豆瓣Subject ID (如: 牛来、哪吒之魔童闹海、长安三万里、浪浪山小妖怪)")
    parser.add_argument("--target", type=int, default=2000, help="目标抓取总评论条数 (默认 2000 条)")
    parser.add_argument("--output_dir", type=str, default=DEFAULT_OUTPUT_DIR, help="输出 JSON 文件所在目录")
    args = parser.parse_args()

    # 识别电影名称与 ID
    movie_name = args.movie
    movie_id = None
    if movie_name in TARGET_MOVIES:
        movie_id = TARGET_MOVIES[movie_name]["id"]
    elif movie_name in ID_TO_NAME:
        movie_id = movie_name
        movie_name = ID_TO_NAME[movie_id]
    else:
        # 支持传入纯数字 ID
        if movie_name.isdigit():
            movie_id = movie_name
            movie_name = f"电影_{movie_id}"
        else:
            print(f"[Error] 未知电影: {movie_name}。支持列表: {list(TARGET_MOVIES.keys())}")
            sys.exit(1)

    cookie = load_douban_cookie()
    if cookie:
        print(f"[Douban] 已成功加载 .env 中的豆瓣鉴权凭证 (长度: {len(cookie)} 字符)")
    else:
        print("[Douban] 未找到登录 Cookie，将使用游客模式 (受豆瓣分页上限保护)")

    crawler = DoubanCrawler(cookie=cookie)
    crawler.crawl_movie(movie_name=movie_name, movie_id=movie_id, target_count=args.target, output_dir=args.output_dir)


if __name__ == "__main__":
    main()
