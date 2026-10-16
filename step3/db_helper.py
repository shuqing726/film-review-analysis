"""
step3/db_helper.py
SQLite 数据库访问与数据交互通用工具模块。
供第四步（文本特征提取、向量化、情感分析、聚类）与第五步（统计分析与可视化）无缝调用。
"""

import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
STEP3_DATA_DIR = BASE_DIR / "step3" / "data"

TARGET_MOVIES = [
    "牛来",
    "哪吒之魔童闹海",
    "长安三万里",
    "浪浪山小妖怪"
]


def get_db_path(movie_name: str) -> Path:
    """获取指定电影数据库文件的路径"""
    return STEP3_DATA_DIR / f"{movie_name}.db"


def get_connection(movie_name: str) -> sqlite3.Connection:
    """获取指定电影数据库的连接对象"""
    db_path = get_db_path(movie_name)
    if not db_path.exists():
        raise FileNotFoundError(f"数据库未找到: {db_path}，请先运行 step3/build_databases.py")
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def load_short_comments(movie_name: str) -> pd.DataFrame:
    """读取指定电影的豆瓣短评 DataFrame"""
    with get_connection(movie_name) as conn:
        df = pd.read_sql_query("SELECT * FROM short_comments ORDER BY votes DESC;", conn)
    return df


def load_long_reviews(movie_name: str) -> pd.DataFrame:
    """读取指定电影的豆瓣长评 DataFrame"""
    with get_connection(movie_name) as conn:
        df = pd.read_sql_query("SELECT * FROM long_reviews ORDER BY votes DESC;", conn)
    return df


def load_all_douban_comments(movie_name: str) -> pd.DataFrame:
    """通过视图读取指定电影的全量豆瓣评论（短评 + 长评）"""
    with get_connection(movie_name) as conn:
        df = pd.read_sql_query("SELECT * FROM v_all_douban_comments ORDER BY votes DESC;", conn)
    return df


def load_bilibili_data(movie_name: str) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """读取指定电影的 B 站视频元数据与高赞热评"""
    with get_connection(movie_name) as conn:
        df_videos = pd.read_sql_query("SELECT * FROM bilibili_videos ORDER BY video_index ASC;", conn)
        df_comments = pd.read_sql_query("SELECT * FROM bilibili_comments ORDER BY like_count DESC;", conn)
    return df_videos, df_comments


def batch_update_sentiment(movie_name: str, table: str, updates: List[Tuple[float, str]]):
    """
    批量更新情感分数
    :param updates: [(sentiment_score, comment_id), ...]
    """
    if table not in ("short_comments", "long_reviews", "bilibili_comments"):
        raise ValueError(f"非法表名: {table}")
    
    with get_connection(movie_name) as conn:
        conn.executemany(f"UPDATE {table} SET sentiment_score = ? WHERE comment_id = ?;", updates)


def batch_update_embeddings(movie_name: str, table: str, updates: List[Tuple[bytes, str]]):
    """
    批量更新向量嵌入 (BLOB)
    :param updates: [(embedding_bytes, comment_id), ...]
    """
    if table not in ("short_comments", "long_reviews", "bilibili_comments"):
        raise ValueError(f"非法表名: {table}")
    
    with get_connection(movie_name) as conn:
        conn.executemany(f"UPDATE {table} SET embedding = ? WHERE comment_id = ?;", updates)


def batch_update_clusters(movie_name: str, table: str, updates: List[Tuple[int, str]]):
    """
    批量更新 KMeans 聚类簇编号
    :param updates: [(cluster_id, comment_id), ...]
    """
    if table not in ("short_comments", "long_reviews"):
        raise ValueError(f"非法表名: {table}")
    
    with get_connection(movie_name) as conn:
        conn.executemany(f"UPDATE {table} SET cluster_id = ? WHERE comment_id = ?;", updates)
