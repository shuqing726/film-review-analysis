"""
step4/compute_features.py
计算豆瓣评论与B站评论的 Jina v5 text-nano (Q4_K_M) 向量嵌入与 SnowNLP 情感得分。
支持断点续算 (可中断/可恢复)、自动批处理与事务持久化。
"""

import argparse
import signal
import sqlite3
import sys
import time
from pathlib import Path
from typing import List, Tuple
import numpy as np
from snownlp import SnowNLP
from tqdm import tqdm
from llama_cpp import Llama

# 路径常量定义
BASE_DIR = Path(__file__).resolve().parent.parent
STEP3_DATA_DIR = BASE_DIR / "step3" / "data"
MODEL_PATH = BASE_DIR / "step4" / "models" / "v5-nano-clustering-Q4_K_M.gguf"

TARGET_MOVIES = [
    "牛来",
    "哪吒之魔童闹海",
    "长安三万里",
    "浪浪山小妖怪"
]

TARGET_TABLES = [
    "short_comments",
    "long_reviews",
    "bilibili_comments"
]

# 全局中断控制标志
INTERRUPTED = False


def sig_handler(signum, frame):
    global INTERRUPTED
    print("\n[!] 捕获到中断信号，正在安全提交当前事务并准备退出...")
    INTERRUPTED = True


signal.signal(signal.SIGINT, sig_handler)
signal.signal(signal.SIGTERM, sig_handler)


def get_connection(movie_name: str) -> sqlite3.Connection:
    db_path = STEP3_DATA_DIR / f"{movie_name}.db"
    if not db_path.exists():
        raise FileNotFoundError(f"数据库未找到: {db_path}")
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    return conn


def compute_sentiment_for_movie(movie_name: str, batch_size: int = 200, force: bool = False):
    """计算指定电影全部评论的 SnowNLP 情感分数 (0~1)"""
    global INTERRUPTED
    if INTERRUPTED:
        return

    conn = get_connection(movie_name)
    try:
        for table in TARGET_TABLES:
            if INTERRUPTED:
                break
            
            cond = "" if force else "WHERE sentiment_score IS NULL"
            query = f"SELECT comment_id, content FROM {table} {cond};"
            rows = conn.execute(query).fetchall()
            
            if not rows:
                print(f"[{movie_name} - {table}] 情感分析: 无待处理记录 (已全部计算完毕)")
                continue

            print(f"[{movie_name} - {table}] 开始计算情感分析，共 {len(rows)} 条待处理...")
            pbar = tqdm(total=len(rows), desc=f"{movie_name}-{table}-SnowNLP", unit="条")
            
            batch_updates = []
            for cid, content in rows:
                if INTERRUPTED:
                    break
                text = (content or "").strip()
                if not text:
                    score = 0.5
                else:
                    try:
                        score = float(SnowNLP(text).sentiments)
                    except Exception:
                        score = 0.5
                
                batch_updates.append((score, cid))
                
                if len(batch_updates) >= batch_size:
                    conn.executemany(
                        f"UPDATE {table} SET sentiment_score = ? WHERE comment_id = ?;",
                        batch_updates
                    )
                    conn.commit()
                    pbar.update(len(batch_updates))
                    batch_updates.clear()
            
            if batch_updates and not INTERRUPTED:
                conn.executemany(
                    f"UPDATE {table} SET sentiment_score = ? WHERE comment_id = ?;",
                    batch_updates
                )
                conn.commit()
                pbar.update(len(batch_updates))
                batch_updates.clear()
            
            pbar.close()
    finally:
        conn.close()


def compute_embeddings_for_movie(
    llm: Llama,
    movie_name: str,
    batch_size: int = 32,
    force: bool = False
):
    """使用 Jina v5 text-nano 计算向量嵌入并写入 SQLite BLOB"""
    global INTERRUPTED
    if INTERRUPTED:
        return

    conn = get_connection(movie_name)
    try:
        for table in TARGET_TABLES:
            if INTERRUPTED:
                break

            cond = "" if force else "WHERE embedding IS NULL"
            query = f"SELECT comment_id, content FROM {table} {cond};"
            rows = conn.execute(query).fetchall()

            if not rows:
                print(f"[{movie_name} - {table}] 向量计算: 无待处理记录 (已全部计算完毕)")
                continue

            print(f"[{movie_name} - {table}] 开始向量化计算，共 {len(rows)} 条待处理...")
            pbar = tqdm(total=len(rows), desc=f"{movie_name}-{table}-Embedding", unit="条")

            for i in range(0, len(rows), batch_size):
                if INTERRUPTED:
                    break
                chunk = rows[i : i + batch_size]
                cids = [r[0] for r in chunk]
                # 对长短评论统一传入，不切分
                texts = [r[1].strip() if (r[1] and r[1].strip()) else "无内容" for r in chunk]

                try:
                    res = llm.create_embedding(texts)
                    updates = []
                    for cid, item in zip(cids, res["data"]):
                        vec = np.array(item["embedding"], dtype=np.float32)
                        updates.append((vec.tobytes(), cid))

                    conn.executemany(
                        f"UPDATE {table} SET embedding = ? WHERE comment_id = ?;",
                        updates
                    )
                    conn.commit()
                    pbar.update(len(chunk))
                except Exception as e:
                    print(f"\n[!] 批量处理出错: {e}，尝试单条容错处理...")
                    # 发生单批异常时回退到逐条执行，保障鲁棒性
                    for cid, text in zip(cids, texts):
                        if INTERRUPTED:
                            break
                        try:
                            single_res = llm.create_embedding(text)
                            vec = np.array(single_res["data"][0]["embedding"], dtype=np.float32)
                            conn.execute(
                                f"UPDATE {table} SET embedding = ? WHERE comment_id = ?;",
                                (vec.tobytes(), cid)
                            )
                            conn.commit()
                        except Exception as inner_e:
                            print(f"[!] 无法处理评论 ID {cid}: {inner_e}")
                        pbar.update(1)

            pbar.close()
    finally:
        conn.close()


def print_progress_summary():
    """打印四部电影在各表的完成度统计"""
    print("\n" + "=" * 70)
    print(f"{'电影名称':<12}{'表名':<18}{'总条数':<10}{'情感计算完成':<15}{'向量计算完成':<15}")
    print("-" * 70)
    for movie in TARGET_MOVIES:
        conn = get_connection(movie)
        for table in TARGET_TABLES:
            total = conn.execute(f"SELECT COUNT(*) FROM {table};").fetchone()[0]
            senti_done = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE sentiment_score IS NOT NULL;").fetchone()[0]
            emb_done = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE embedding IS NOT NULL;").fetchone()[0]
            print(f"{movie:<12}{table:<18}{total:<10}{senti_done:<15}{emb_done:<15}")
        conn.close()
    print("=" * 70 + "\n")


def main():
    parser = argparse.ArgumentParser(description="Jina v5 Nano 向量化与 SnowNLP 情感特征计算")
    parser.add_argument("--movies", type=str, default="all", help="电影名称，用逗号分隔，或 'all'")
    parser.add_argument("--batch-size", type=int, default=32, help="Embedding 推理批大小 (默认 32)")
    parser.add_argument("--threads", type=int, default=10, help="CPU 推理线程数 (默认 10)")
    parser.add_argument("--skip-sentiment", action="store_true", help="跳过情感分析")
    parser.add_argument("--skip-embedding", action="store_true", help="跳过向量计算")
    parser.add_argument("--force", action="store_true", help="强制重新计算已有结果")
    parser.add_argument("--status", action="store_true", help="仅查看当前处理进度状态")
    args = parser.parse_args()

    if args.status:
        print_progress_summary()
        return

    if args.movies == "all":
        movies = TARGET_MOVIES
    else:
        movies = [m.strip() for m in args.movies.split(",") if m.strip()]

    print("[*] 正在检查当前各数据库特征计算状态...")
    print_progress_summary()

    # 1. SnowNLP 情感分析处理 (纯 CPU 极速运算，毫秒级)
    if not args.skip_sentiment:
        print("\n>>> 步骤 4.1: 执行 SnowNLP 情感分析计算...")
        for movie in movies:
            if INTERRUPTED:
                break
            compute_sentiment_for_movie(movie, batch_size=200, force=args.force)

    # 2. Jina v5 text-nano (Q4_K_M) 向量计算
    if not args.skip_embedding and not INTERRUPTED:
        if not MODEL_PATH.exists():
            raise FileNotFoundError(f"GGUF 模型文件不存在: {MODEL_PATH}")

        print("\n>>> 步骤 4.2: 初始化 Jina v5 text-nano (Q4_K_M) GGUF 模型...")
        t_load = time.time()
        llm = Llama(
            model_path=str(MODEL_PATH),
            embedding=True,
            n_ctx=2048,
            n_batch=2048,
            n_ubatch=2048,
            n_threads=args.threads,
            verbose=False
        )
        print(f"[*] 模型载入成功，耗时 {time.time()-t_load:.2f} 秒")

        for movie in movies:
            if INTERRUPTED:
                break
            compute_embeddings_for_movie(llm, movie, batch_size=args.batch_size, force=args.force)

    print("\n[*] 处理流程结束，当前最终状态统计:")
    print_progress_summary()


if __name__ == "__main__":
    main()
