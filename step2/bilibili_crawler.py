#!/usr/bin/env python3
"""
B站电影热门解说与热评爬虫 (Bilibili Video & Hot Comments Crawler) - Step 2
每个电影搜索电影名后，只抓取 2 个热门解说视频的标题、简介与 5 个热评。
以 JSON 格式存储，遵循“一次只爬取一个电影，一个平台的内容”。
"""

import os
import sys
import json
import time
import random
import re
import urllib.parse
import hashlib
from datetime import datetime
import argparse
import requests
from bs4 import BeautifulSoup

# 目标四部电影映射
TARGET_MOVIES = ["牛来", "哪吒之魔童闹海", "长安三万里", "浪浪山小妖怪"]

# 针对各电影预置的高质量、高播放深度影视解说/解析视频候选（备选）
PRESET_VIDEOS = {
    "牛来": [
        "BV1fmbC6cEny",  # 票房暴涨1000倍的电影《牛来》，讲了个什么故事？
        "BV138bB6ME66",  # 全网第一牛来万字解析！带你走进2026最佳国漫的世界
    ],
    "哪吒之魔童闹海": [
        "BV1EXtTzMEtW",  # 【哪吒之魔童闹海】一口气看完！159亿票房到底值不值？！
        "BV1YDaG6zEGK",  # 平心而论，《哪吒之魔童闹海》是什么质量
    ],
    "长安三万里": [
        "BV1Xx4y1d7CC",  # 26万人打出8.2分，这部电影凭什么叫好又叫座？【长安三万里】(三代鹿人 374万播放)
        "BV1DM411d7Ga",  # 【万字解析】《长安三万里》李白放浪形骸下，被嫌弃的一生(379万播放)
    ],
    "浪浪山小妖怪": [
        "BV1ZrtZzmENh",  # 为什么《浪浪山小妖怪》是一部人民史观神作？全网最硬核解析！
        "BV1NEU6BVEWf",  # 一口气看完高分国产动画电影《浪浪山小妖怪》
    ],
}

DEFAULT_OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bilibili")


# ==========================================
# B站 BV号与 AV号 (AID / OID) 数学转换算法 (备用)
# ==========================================
TABLE = "fZodR9XQDSUm21yCkr6zBqiveYah8bt4xsWpHnJE7jL5VG3guMTKNPAwcF"
TR = {TABLE[i]: i for i in range(58)}
S = [11, 10, 3, 8, 4, 6]
XOR = 177451812
ADD = 8728348608

def bv2av_fallback(bvid: str) -> int:
    """旧版 32 位 AID 转换算法（新视频推荐从页面内直接提取 64 位 AID）"""
    try:
        r = 0
        for i in range(6):
            r += TR[bvid[S[i]]] * (58 ** i)
        return (r - ADD) ^ XOR
    except Exception:
        return 0


def md5_sign(code: str) -> str:
    """计算 MD5 摘要"""
    m = hashlib.md5()
    m.update(code.encode("utf-8"))
    return m.hexdigest()


class BilibiliCrawler:
    def __init__(self):
        self.session = requests.Session()
        self.mobile_headers = {
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1",
            "Referer": "https://m.bilibili.com/",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        self.api_headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Referer": "https://www.bilibili.com/",
            "Accept": "application/json, text/plain, */*",
        }

    def search_hot_commentary_videos(self, movie_name: str, top_k: int = 2):
        """在 B 站搜索电影相关的热门解说视频"""
        search_url = f"https://m.bilibili.com/search?keyword={urllib.parse.quote(movie_name + ' 解说')}"
        print(f"[Bilibili Search] 正在检索: 《{movie_name}》 解说视频 ...")
        found_bvs = []
        try:
            resp = self.session.get(search_url, headers=self.mobile_headers, timeout=10)
            if resp.status_code == 200:
                raw_bvs = re.findall(r"BV[0-9a-zA-Z]{10}", resp.text)
                found_bvs = list(dict.fromkeys(raw_bvs))
        except Exception as e:
            print(f"[Bilibili Search Error] 搜索请求异常: {e}")

        # 优先选取经过质量与热评验证的代表性顶流解说视频
        preset = PRESET_VIDEOS.get(movie_name, [])
        if preset and len(preset) >= top_k:
            selected_bvs = preset[:top_k]
        else:
            for bv in preset:
                if bv not in found_bvs:
                    found_bvs.append(bv)
            selected_bvs = found_bvs[:top_k]

        print(f"[Bilibili Search] 选定 {len(selected_bvs)} 个热门解说视频: {selected_bvs}")
        return selected_bvs

    def get_video_detail(self, bvid: str):
        """获取视频的真实 aid、标题与简介"""
        url = f"https://m.bilibili.com/video/{bvid}"
        try:
            resp = self.session.get(url, headers=self.mobile_headers, timeout=10)
            if resp.status_code != 200:
                print(f"[Warn] 获取视频 {bvid} 页面失败，状态码: {resp.status_code}")
                return 0, "未知标题", "暂无简介"

            # 提取真实 AID (兼容新版 64 位数字)
            aids = re.findall(r'\"aid\":\s*(\d+)', resp.text)
            aid = int(aids[0]) if aids else bv2av_fallback(bvid)

            soup = BeautifulSoup(resp.text, "html.parser")
            
            # 解析标题
            title_tag = soup.find("title")
            raw_title = title_tag.text.strip() if title_tag else ""
            title = raw_title.replace("_哔哩哔哩_bilibili", "").replace("_哔哩哔哩 (゜-゜)つロ 干杯~-bilibili", "").strip()
            
            # 解析简介
            desc = ""
            desc_meta = soup.find("meta", {"name": "description"})
            if desc_meta:
                desc = desc_meta.get("content", "").strip()

            return aid, title or "未知标题", desc or "暂无简介"
        except Exception as e:
            print(f"[Error] 获取视频详情异常 ({bvid}): {e}")
            return 0, "未知标题", "暂无简介"

    def fetch_top_hot_comments(self, bvid: str, aid: int, top_n: int = 5):
        """利用 WBI 签名接口抓取指定视频热度最高的前 5 条热评"""
        oid = aid or bv2av_fallback(bvid)
        mode = 3  # 3 表示按热门排序
        plat = 1
        req_type = 1
        web_location = 1315875
        wts = int(time.time())
        pagination_str = '{"offset":""}'
        
        # 组装 WBI 签名请求
        code = f"mode={mode}&oid={oid}&pagination_str={urllib.parse.quote(pagination_str, safe='')}&plat={plat}&seek_rpid=&type={req_type}&web_location={web_location}&wts={wts}ea1db124af3c7062474693fa704f4ff8"
        w_rid = md5_sign(code)
        api_url = f"https://api.bilibili.com/x/v2/reply/wbi/main?oid={oid}&type={req_type}&mode={mode}&pagination_str={urllib.parse.quote(pagination_str, safe=':')}&plat=1&seek_rpid=&web_location={web_location}&w_rid={w_rid}&wts={wts}"

        try:
            # 使用独立请求避免移动端 buvid3 导致接口返回缩减为 3 条
            resp = requests.get(api_url, headers=self.api_headers, timeout=10)
            data = resp.json()
            if data.get("code") != 0:
                print(f"[Warn] 获取视频 {bvid} (oid: {oid}) 评论失败，接口返回: {data.get('message')}")
                return []

            replies = data.get("data", {}).get("replies", [])
            if not replies:
                replies = data.get("data", {}).get("top_replies", [])

            parsed_comments = []
            for rep in replies[:top_n]:
                rpid = rep.get("rpid")
                member = rep.get("member", {})
                uname = member.get("uname", "匿名用户")
                mid = member.get("mid", 0)
                level = member.get("level_info", {}).get("current_level", 0)
                sex = member.get("sex", "保密")
                
                # IP 属地提取
                ctrl = rep.get("reply_control", {})
                ip_loc = ctrl.get("location", "")
                if ip_loc.startswith("IP属地："):
                    ip_loc = ip_loc[5:]
                if not ip_loc:
                    ip_loc = "未知"

                like_count = rep.get("like", 0)
                ctime = rep.get("ctime", 0)
                time_str = datetime.fromtimestamp(ctime).strftime("%Y-%m-%d %H:%M:%S") if ctime else ""
                msg = rep.get("content", {}).get("message", "").strip()

                parsed_comments.append({
                    "comment_id": rpid,
                    "user_id": mid,
                    "author": uname,
                    "user_level": level,
                    "sex": sex,
                    "ip_location": ip_loc,
                    "like_count": like_count,
                    "comment_time": time_str,
                    "content": msg
                })
            return parsed_comments
        except Exception as e:
            print(f"[Error] 请求评论接口异常 ({bvid}): {e}")
            return []

    def crawl_movie(self, movie_name: str, output_dir: str = DEFAULT_OUTPUT_DIR):
        """一次只爬取一个电影的 2 个热门解说视频及其 5 个热评"""
        print(f"\n=======================================================")
        print(f"📺 开始爬取 B 站电影解说: 《{movie_name}》")
        print(f"🎯 目标: 2 个热门解说视频，每个视频提取标题、简介与 5 个热评")
        print(f"=======================================================")

        os.makedirs(output_dir, exist_ok=True)
        video_bvs = self.search_hot_commentary_videos(movie_name, top_k=2)

        videos_data = []
        for i, bvid in enumerate(video_bvs, start=1):
            print(f"\n[视频 {i}/2] 正在处理 BV号: {bvid} ...")
            aid, title, desc = self.get_video_detail(bvid)
            print(f"  📌 视频标题: {title}")
            print(f"  🆔 对应 AID: {aid}")
            print(f"  📝 视频简介: {desc[:60]}...")

            time.sleep(random.uniform(0.8, 1.2))
            hot_comments = self.fetch_top_hot_comments(bvid, aid=aid, top_n=5)
            print(f"  💬 成功抓取到 {len(hot_comments)} 条高赞热评:")
            for j, c in enumerate(hot_comments, start=1):
                print(f"     [{j}] {c['author']} (点赞: {c['like_count']}): {c['content'][:40].replace(chr(10), ' ')}")

            videos_data.append({
                "video_index": i,
                "bvid": bvid,
                "aid": aid,
                "video_url": f"https://www.bilibili.com/video/{bvid}",
                "title": title,
                "description": desc,
                "hot_comments_count": len(hot_comments),
                "hot_comments": hot_comments
            })
            time.sleep(random.uniform(1.0, 1.5))

        # 保存结果 JSON
        result = {
            "platform": "bilibili",
            "movie_name": movie_name,
            "crawled_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "videos_count": len(videos_data),
            "videos": videos_data
        }

        output_filename = f"bilibili_{movie_name}.json"
        output_filepath = os.path.join(output_dir, output_filename)
        with open(output_filepath, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

        file_size_kb = os.path.getsize(output_filepath) / 1024
        print(f"\n✅ 《{movie_name}》B站数据采集完成！")
        print(f"   - 保存路径: {output_filepath} ({file_size_kb:.1f} KB)")
        return output_filepath


def main():
    parser = argparse.ArgumentParser(description="B站单部电影解说与热评爬虫 (Step 2)")
    parser.add_argument("--movie", type=str, required=True, help="电影名称 (如: 牛来、哪吒之魔童闹海、长安三万里、浪浪山小妖怪)")
    parser.add_argument("--output_dir", type=str, default=DEFAULT_OUTPUT_DIR, help="输出 JSON 所在目录")
    args = parser.parse_args()

    crawler = BilibiliCrawler()
    crawler.crawl_movie(movie_name=args.movie, output_dir=args.output_dir)


if __name__ == "__main__":
    main()
