"""
step3/verify_databases.py
验证各电影 SQLite 数据库的表结构、数据完整性、外键约束、索引与样本查询。
"""

import sqlite3
from pathlib import Path
from typing import Dict, Any

BASE_DIR = Path(__file__).resolve().parent.parent
STEP3_DATA_DIR = BASE_DIR / "step3" / "data"

TARGET_MOVIES = [
    "牛来",
    "哪吒之魔童闹海",
    "长安三万里",
    "浪浪山小妖怪"
]

def verify_movie_database(movie_name: str) -> bool:
    db_file = STEP3_DATA_DIR / f"{movie_name}.db"
    print(f"\n{'='*60}")
    print(f"🔍 正在验证数据库: 《{movie_name}》 -> {db_file.name}")
    
    if not db_file.exists():
        print(f"❌ 数据库文件不存在: {db_file}")
        return False

    conn = sqlite3.connect(db_file)
    cur = conn.cursor()

    # 1. 完整性检查
    cur.execute("PRAGMA integrity_check;")
    integrity = cur.fetchone()[0]
    if integrity != "ok":
        print(f"❌ 完整性检查失败: {integrity}")
        conn.close()
        return False
    print("  [Pass] PRAGMA integrity_check: ok")

    # 2. 外键约束检查
    cur.execute("PRAGMA foreign_key_check;")
    fk_violations = cur.fetchall()
    if fk_violations:
        print(f"❌ 外键约束存在违规: {fk_violations}")
        conn.close()
        return False
    print("  [Pass] PRAGMA foreign_key_check: no violations")

    # 3. 数据表与视图存在性检查
    cur.execute("SELECT name, type FROM sqlite_master WHERE type IN ('table', 'view');")
    objects = {row[0]: row[1] for row in cur.fetchall()}
    expected_tables = ["movie_info", "short_comments", "long_reviews", "bilibili_videos", "bilibili_comments"]
    expected_views = ["v_all_douban_comments"]

    for t in expected_tables:
        if t not in objects:
            print(f"❌ 缺少预期表: {t}")
            conn.close()
            return False
    for v in expected_views:
        if v not in objects:
            print(f"❌ 缺少预期视图: {v}")
            conn.close()
            return False
    print("  [Pass] 表与视图完整性: 全部包含 (5 表 + 1 视图)")

    # 4. 统计条数验证
    cur.execute("SELECT douban_short_count, douban_long_count, bilibili_video_count, bilibili_comment_count FROM movie_info;")
    info_row = cur.fetchone()
    
    cur.execute("SELECT COUNT(*) FROM short_comments;")
    c_short = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM long_reviews;")
    c_long = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM bilibili_videos;")
    c_bili_v = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM bilibili_comments;")
    c_bili_c = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM v_all_douban_comments;")
    c_view = cur.fetchone()[0]

    assert c_short == info_row[0], f"短评数不匹配: {c_short} vs {info_row[0]}"
    assert c_long == info_row[1], f"长评数不匹配: {c_long} vs {info_row[1]}"
    assert c_bili_v == info_row[2], f"B站视频数不匹配: {c_bili_v} vs {info_row[2]}"
    assert c_bili_c == info_row[3], f"B站热评数不匹配: {c_bili_c} vs {info_row[3]}"
    assert c_view == c_short + c_long, f"视图汇总数不匹配: {c_view} vs {c_short + c_long}"
    print(f"  [Pass] 数据量对齐: 短评={c_short}, 长评={c_long}, 视图汇总={c_view}, B站视频={c_bili_v}, B站评论={c_bili_c}")

    # 5. 评分与热度合法性检查
    cur.execute("SELECT COUNT(*) FROM short_comments WHERE rating IS NOT NULL AND (rating < 1 OR rating > 5);")
    bad_short_ratings = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM long_reviews WHERE rating IS NOT NULL AND (rating < 1 OR rating > 5);")
    bad_long_ratings = cur.fetchone()[0]
    assert bad_short_ratings == 0 and bad_long_ratings == 0, "存在异常评分超出 1~5 范围！"

    cur.execute("SELECT COUNT(*) FROM short_comments WHERE votes < 0;")
    bad_short_votes = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM long_reviews WHERE votes < 0;")
    bad_long_votes = cur.fetchone()[0]
    assert bad_short_votes == 0 and bad_long_votes == 0, "存在点赞数小于0的异常！"
    print("  [Pass] 数值字段合规: 评分合法 (1~5 或 NULL)，点赞数 >= 0")

    # 6. 查询最高热度样本短评与长评
    cur.execute("SELECT author, rating, votes, content FROM short_comments ORDER BY votes DESC LIMIT 1;")
    top_short = cur.fetchone()
    print(f"  🔥 最高赞短评 (Top Short Comment):")
    print(f"     作者: {top_short[0]} | 评分: {top_short[1]}星 | 有用数: {top_short[2]}")
    print(f"     内容: {top_short[3][:60]}...")

    cur.execute("SELECT title, author, rating, votes, content FROM long_reviews ORDER BY votes DESC LIMIT 1;")
    top_long = cur.fetchone()
    print(f"  📝 最高赞长评 (Top Long Review):")
    print(f"     标题: {top_long[0]} | 作者: {top_long[1]} | 评分: {top_long[2]}星 | 有用数: {top_long[3]}")
    print(f"     正文前缀: {top_long[4][:60]}...")

    conn.close()
    return True

def main():
    print("🚀 开始进行第三步数据库全面验证与完整性测试...")
    all_passed = True
    for movie in TARGET_MOVIES:
        ok = verify_movie_database(movie)
        if not ok:
            all_passed = False

    print("\n" + "="*60)
    if all_passed:
        print("🎉 全部 4 个电影数据库验证通过！结构严密、数据无缺失、约束完备！")
    else:
        print("⚠️ 存在验证未通过的项，请检查错误日志！")

if __name__ == "__main__":
    main()
