"""
step3/build_databases.py
将豆瓣与B站采集到的数据进行统一格式清洗与标准化，
并分别存入各动画电影的独立 SQLite 数据库中。
"""

import json
import os
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

# 根目录与路径常量
BASE_DIR = Path(__file__).resolve().parent.parent
STEP2_DATA_DIR = BASE_DIR / "step2" / "data"
STEP3_DATA_DIR = BASE_DIR / "step3" / "data"

TARGET_MOVIES = [
    "牛来",
    "哪吒之魔童闹海",
    "长安三万里",
    "浪浪山小妖怪"
]

def init_database(db_path: Path) -> sqlite3.Connection:
    """初始化 SQLite 数据库与数据表结构"""
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    
    with conn:
        # 1. 影片信息表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS movie_info (
                movie_name TEXT PRIMARY KEY,
                douban_id TEXT,
                douban_short_count INTEGER DEFAULT 0,
                douban_long_count INTEGER DEFAULT 0,
                bilibili_video_count INTEGER DEFAULT 0,
                bilibili_comment_count INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 2. 豆瓣短评表 (短评论独立存储)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS short_comments (
                comment_id TEXT PRIMARY KEY,
                movie_name TEXT NOT NULL,
                movie_id TEXT NOT NULL,
                author TEXT,
                user_url TEXT,
                rating INTEGER,
                votes INTEGER DEFAULT 0,
                comment_time TEXT,
                content TEXT NOT NULL,
                url TEXT,
                sentiment_score REAL,
                embedding BLOB,
                cluster_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 3. 豆瓣长评表 (长评论独立存储)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS long_reviews (
                comment_id TEXT PRIMARY KEY,
                movie_name TEXT NOT NULL,
                movie_id TEXT NOT NULL,
                title TEXT,
                author TEXT,
                user_url TEXT,
                rating INTEGER,
                votes INTEGER DEFAULT 0,
                comment_time TEXT,
                content TEXT NOT NULL,
                url TEXT,
                sentiment_score REAL,
                embedding BLOB,
                cluster_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 4. B站视频表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bilibili_videos (
                bvid TEXT PRIMARY KEY,
                aid INTEGER,
                movie_name TEXT NOT NULL,
                video_url TEXT,
                title TEXT NOT NULL,
                description TEXT,
                hot_comments_count INTEGER DEFAULT 0,
                video_index INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 5. B站热评表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bilibili_comments (
                comment_id TEXT PRIMARY KEY,
                bvid TEXT NOT NULL,
                movie_name TEXT NOT NULL,
                user_id TEXT,
                author TEXT,
                user_level INTEGER,
                sex TEXT,
                ip_location TEXT,
                like_count INTEGER DEFAULT 0,
                comment_time TEXT,
                content TEXT NOT NULL,
                sentiment_score REAL,
                embedding BLOB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(bvid) REFERENCES bilibili_videos(bvid) ON DELETE CASCADE
            );
        """)

        # 6. 统一视图：方便跨短评与长评做全量分析
        conn.execute("DROP VIEW IF EXISTS v_all_douban_comments;")
        conn.execute("""
            CREATE VIEW v_all_douban_comments AS
            SELECT 
                'short_comment' AS comment_type,
                comment_id,
                movie_name,
                movie_id,
                '' AS title,
                author,
                user_url,
                rating,
                votes,
                comment_time,
                content,
                url,
                sentiment_score,
                embedding,
                cluster_id,
                created_at
            FROM short_comments
            UNION ALL
            SELECT 
                'long_review' AS comment_type,
                comment_id,
                movie_name,
                movie_id,
                title,
                author,
                user_url,
                rating,
                votes,
                comment_time,
                content,
                url,
                sentiment_score,
                embedding,
                cluster_id,
                created_at
            FROM long_reviews;
        """)

        # 7. 创建性能与检索索引
        conn.execute("CREATE INDEX IF NOT EXISTS idx_short_rating ON short_comments(rating);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_short_votes ON short_comments(votes DESC);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_short_cluster ON short_comments(cluster_id);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_short_sentiment ON short_comments(sentiment_score);")

        conn.execute("CREATE INDEX IF NOT EXISTS idx_long_rating ON long_reviews(rating);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_long_votes ON long_reviews(votes DESC);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_long_cluster ON long_reviews(cluster_id);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_long_sentiment ON long_reviews(sentiment_score);")

        conn.execute("CREATE INDEX IF NOT EXISTS idx_bili_comments_bvid ON bilibili_comments(bvid);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_bili_comments_likes ON bilibili_comments(like_count DESC);")

    return conn


def clean_text(text: Optional[str]) -> str:
    """清洗文本空白字符"""
    if text is None:
        return ""
    return text.strip()


def parse_rating(val: Any) -> Optional[int]:
    """标准化评分值 (1~5 或 None)"""
    if val is None or val == "":
        return None
    try:
        r = int(val)
        return r if 1 <= r <= 5 else None
    except (ValueError, TypeError):
        return None


def parse_votes(val: Any) -> int:
    """标准化热度/点赞/有用数"""
    if val is None:
        return 0
    try:
        return max(0, int(val))
    except (ValueError, TypeError):
        return 0


def parse_time(val: Any) -> Optional[str]:
    """标准化时间字符串，空串转为 NULL"""
    if not val:
        return None
    s = str(val).strip()
    return s if s else None


def import_douban_data(conn: sqlite3.Connection, movie_name: str) -> tuple[int, int, str]:
    """导入豆瓣短评与长评到 SQLite 数据库"""
    douban_json_path = STEP2_DATA_DIR / "douban" / f"douban_{movie_name}.json"
    if not douban_json_path.exists():
        print(f"⚠️ 未找到豆瓣数据文件: {douban_json_path}")
        return 0, 0, ""

    with open(douban_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    movie_id = str(data.get("movie_id", ""))
    comments = data.get("comments", [])

    short_records = []
    long_records = []

    for c in comments:
        cid = str(c.get("comment_id", "")).strip()
        if not cid:
            continue

        c_type = c.get("comment_type", "")
        author = clean_text(c.get("author"))
        user_url = clean_text(c.get("user_url"))
        rating = parse_rating(c.get("rating"))
        votes = parse_votes(c.get("votes"))
        ctime = parse_time(c.get("comment_time"))
        content = clean_text(c.get("content"))
        url = clean_text(c.get("url"))
        title = clean_text(c.get("title"))

        if c_type == "short_comment":
            short_records.append((
                cid,
                movie_name,
                movie_id,
                author,
                user_url,
                rating,
                votes,
                ctime,
                content,
                url
            ))
        elif c_type == "long_review":
            # 如果长评正文为空但有标题，以标题作为核心内容备选，确保后续NLP不遗漏
            if not content and title:
                content = title

            long_records.append((
                cid,
                movie_name,
                movie_id,
                title,
                author,
                user_url,
                rating,
                votes,
                ctime,
                content,
                url
            ))

    with conn:
        # 批量写入短评
        conn.executemany("""
            INSERT OR REPLACE INTO short_comments (
                comment_id, movie_name, movie_id, author, user_url,
                rating, votes, comment_time, content, url
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, short_records)

        # 批量写入长评
        conn.executemany("""
            INSERT OR REPLACE INTO long_reviews (
                comment_id, movie_name, movie_id, title, author, user_url,
                rating, votes, comment_time, content, url
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, long_records)

    return len(short_records), len(long_records), movie_id


def import_bilibili_data(conn: sqlite3.Connection, movie_name: str) -> tuple[int, int]:
    """导入 B 站热门解说视频与热评到 SQLite 数据库"""
    bili_json_path = STEP2_DATA_DIR / "bilibili" / f"bilibili_{movie_name}.json"
    if not bili_json_path.exists():
        print(f"⚠️ 未找到B站数据文件: {bili_json_path}")
        return 0, 0

    with open(bili_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    videos = data.get("videos", [])
    video_records = []
    comment_records = []

    for v in videos:
        bvid = clean_text(v.get("bvid"))
        if not bvid:
            continue
        aid = v.get("aid")
        try:
            aid = int(aid) if aid is not None else None
        except (ValueError, TypeError):
            aid = None

        v_url = clean_text(v.get("video_url"))
        title = clean_text(v.get("title"))
        desc = clean_text(v.get("description"))
        v_idx = v.get("video_index", 1)
        hot_comments = v.get("hot_comments", [])

        video_records.append((
            bvid,
            aid,
            movie_name,
            v_url,
            title,
            desc,
            len(hot_comments),
            v_idx
        ))

        for hc in hot_comments:
            cid = str(hc.get("comment_id", "")).strip()
            if not cid:
                continue
            uid = str(hc.get("user_id", "")).strip()
            author = clean_text(hc.get("author"))
            level = hc.get("user_level")
            sex = clean_text(hc.get("sex"))
            ip = clean_text(hc.get("ip_location"))
            likes = parse_votes(hc.get("like_count"))
            ctime = parse_time(hc.get("comment_time"))
            content = clean_text(hc.get("content"))

            comment_records.append((
                cid,
                bvid,
                movie_name,
                uid,
                author,
                level,
                sex,
                ip,
                likes,
                ctime,
                content
            ))

    with conn:
        conn.executemany("""
            INSERT OR REPLACE INTO bilibili_videos (
                bvid, aid, movie_name, video_url, title,
                description, hot_comments_count, video_index
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """, video_records)

        conn.executemany("""
            INSERT OR REPLACE INTO bilibili_comments (
                comment_id, bvid, movie_name, user_id, author,
                user_level, sex, ip_location, like_count, comment_time, content
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, comment_records)

    return len(video_records), len(comment_records)


def build_database_for_movie(movie_name: str) -> Dict[str, Any]:
    """为单部电影创建并构建 SQLite 数据库"""
    db_file = STEP3_DATA_DIR / f"{movie_name}.db"
    print(f"\n=======================================================")
    print(f"📦 正在构建数据库: 《{movie_name}》 -> {db_file}")

    conn = init_database(db_file)
    
    short_cnt, long_cnt, movie_id = import_douban_data(conn, movie_name)
    bili_v_cnt, bili_c_cnt = import_bilibili_data(conn, movie_name)

    # 记录或更新 movie_info
    with conn:
        conn.execute("""
            INSERT OR REPLACE INTO movie_info (
                movie_name, douban_id, douban_short_count, douban_long_count,
                bilibili_video_count, bilibili_comment_count, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP);
        """, (movie_name, movie_id, short_cnt, long_cnt, bili_v_cnt, bili_c_cnt))

    # 查验总数
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM short_comments;")
    actual_short = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM long_reviews;")
    actual_long = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM bilibili_videos;")
    actual_bili_v = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM bilibili_comments;")
    actual_bili_c = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM v_all_douban_comments;")
    actual_all_douban = cur.fetchone()[0]

    conn.close()

    file_size_kb = db_file.stat().st_size / 1024.0

    print(f"✅ 构建完成: 《{movie_name}》")
    print(f"   - 豆瓣短评表 (short_comments): {actual_short} 条")
    print(f"   - 豆瓣长评表 (long_reviews):   {actual_long} 条")
    print(f"   - 豆瓣全量视图 (v_all_douban):  {actual_all_douban} 条")
    print(f"   - B站视频表 (bilibili_videos): {actual_bili_v} 条")
    print(f"   - B站热评表 (bilibili_comments): {actual_bili_c} 条")
    print(f"   - 数据库文件大小: {file_size_kb:.2f} KB ({db_file})")

    return {
        "movie_name": movie_name,
        "db_file": str(db_file),
        "db_size_kb": file_size_kb,
        "short_count": actual_short,
        "long_count": actual_long,
        "total_douban": actual_all_douban,
        "bili_videos": actual_bili_v,
        "bili_comments": actual_bili_c
    }


def main():
    STEP3_DATA_DIR.mkdir(parents=True, exist_ok=True)
    summary_results = []
    
    print("🚀 开始执行第三步：标准化数据并写入各电影独立 SQLite 数据库...")
    for movie in TARGET_MOVIES:
        res = build_database_for_movie(movie)
        summary_results.append(res)

    print("\n" + "="*70)
    print("📊 第三步数据库入库总览统计：")
    print(f"{'电影名称':<12} | {'短评数':<6} | {'长评数':<6} | {'豆瓣汇总':<8} | {'B站视频':<6} | {'B站评论':<6} | {'文件大小':<10}")
    print("-" * 70)
    for r in summary_results:
        print(f"{r['movie_name']:<12} | {r['short_count']:<8} | {r['long_count']:<8} | {r['total_douban']:<10} | {r['bili_videos']:<8} | {r['bili_comments']:<8} | {r['db_size_kb']:.1f} KB")
    print("="*70)
    print("✨ 所有 4 部电影数据库构建与写入全部顺利完成！")


if __name__ == "__main__":
    main()
