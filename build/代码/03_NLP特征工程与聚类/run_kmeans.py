"""
step4/run_kmeans.py
对四部国产动画电影的评论向量分别执行 KMeans 聚类 (k=20 簇)。
将聚类簇编号 cluster_id (0~19) 回写至 short_comments 与 long_reviews 表，
并提取每个簇的核心关键词、情感分布、评分偏向及最具代表性评论。
"""

import json
import sqlite3
from pathlib import Path
from typing import Dict, List, Tuple
import jieba
import numpy as np
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer

BASE_DIR = Path(__file__).resolve().parent.parent
STEP3_DATA_DIR = BASE_DIR / "step3" / "data"
OUTPUTS_DIR = BASE_DIR / "step4" / "outputs"
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

TARGET_MOVIES = [
    "牛来",
    "哪吒之魔童闹海",
    "长安三万里",
    "浪浪山小妖怪"
]

STOP_WORDS = {
    "的", "了", "在", "是", "我", "有", "和", "就", "不", "人", "都", "一", "一个",
    "上", "也", "很", "到", "说", "要", "去", "你", "会", "着", "没有", "看", "电影",
    "动画", "觉得", "还是", "但是", "虽然", "感觉", "真的", "比较", "这个", "那个",
    "什么", "自己", "出来", "就是", "其实", "这部", "对于", "一部", "大家", "可能",
    "而且", "不过", "如果", "因为", "所以", "这样", "那样", "怎么", "已经", "只有",
    "还有", "很多", "一些", "非常", "特别", "可以", "之", "与", "及", "等", "及", "更"
}


def chinese_tokenizer(text: str) -> List[str]:
    """中文分词并过滤停用词与单字/标点符号"""
    words = jieba.cut(text)
    return [w.strip() for w in words if len(w.strip()) > 1 and w.strip() not in STOP_WORDS]


def get_connection(movie_name: str) -> sqlite3.Connection:
    db_path = STEP3_DATA_DIR / f"{movie_name}.db"
    return sqlite3.connect(db_path)


def process_movie_kmeans(movie_name: str, n_clusters: int = 20) -> Dict:
    print(f"\n{'='*25} 处理电影: 《{movie_name}》 KMeans (k={n_clusters}) {'='*25}")
    conn = get_connection(movie_name)
    
    # 1. 查询所有带有向量的豆瓣短评与长评
    query = """
    SELECT 'short_comments' AS tbl, comment_id, content, rating, votes, sentiment_score, embedding
    FROM short_comments WHERE embedding IS NOT NULL
    UNION ALL
    SELECT 'long_reviews' AS tbl, comment_id, content, rating, votes, sentiment_score, embedding
    FROM long_reviews WHERE embedding IS NOT NULL;
    """
    rows = conn.execute(query).fetchall()
    
    if not rows:
        print(f"[!] 错误: 《{movie_name}》未查询到已计算的向量数据，请先执行 compute_features.py")
        conn.close()
        return {}

    total_comments = len(rows)
    print(f"[*] 成功加载 {total_comments} 条评论向量...")

    tbls = [r[0] for r in rows]
    cids = [r[1] for r in rows]
    contents = [r[2] for r in rows]
    ratings = [r[3] for r in rows]
    votes = [r[4] for r in rows]
    sentiments = [r[5] for r in rows]
    vectors = np.array([np.frombuffer(r[6], dtype=np.float32) for r in rows])

    # 2. 向量归一化 (L2) 使得欧氏距离与余弦相似度单调等价
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    normalized_vectors = vectors / norms

    # 3. 运行 KMeans
    print(f"[*] 正在拟合 KMeans (n_clusters={n_clusters}, random_state=42)...")
    km = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    labels = km.fit_predict(normalized_vectors)

    # 4. 回写 cluster_id 到数据库
    print("[*] 正在将聚类簇编号回写至 SQLite 数据库...")
    short_updates = []
    long_updates = []
    for tbl, cid, cluster_id in zip(tbls, cids, labels):
        if tbl == "short_comments":
            short_updates.append((int(cluster_id), cid))
        else:
            long_updates.append((int(cluster_id), cid))

    if short_updates:
        conn.executemany("UPDATE short_comments SET cluster_id = ? WHERE comment_id = ?;", short_updates)
    if long_updates:
        conn.executemany("UPDATE long_reviews SET cluster_id = ? WHERE comment_id = ?;", long_updates)
    conn.commit()
    conn.close()
    print("[+] 数据库 cluster_id 更新完毕！")

    # 5. 分析每个簇的特征
    print("[*] 正在提取各聚类簇主题关键词与代表性评论...")
    clusters_info = []
    
    # 构建 TF-IDF 提取器
    tfidf = TfidfVectorizer(tokenizer=chinese_tokenizer, max_features=3000)
    try:
        tfidf_matrix = tfidf.fit_transform(contents)
        feature_names = np.array(tfidf.get_feature_names_out())
    except Exception as e:
        print(f"[!] TF-IDF 提取失败: {e}")
        tfidf_matrix = None
        feature_names = np.array([])

    for c in range(n_clusters):
        c_mask = (labels == c)
        c_size = int(np.sum(c_mask))
        if c_size == 0:
            continue

        c_indices = np.where(c_mask)[0]
        c_sentiments = [sentiments[i] for i in c_indices if sentiments[i] is not None]
        c_ratings = [ratings[i] for i in c_indices if ratings[i] is not None]
        c_votes = [votes[i] for i in c_indices if votes[i] is not None]

        avg_sentiment = float(np.mean(c_sentiments)) if c_sentiments else 0.5
        pos_ratio = float(np.mean([s >= 0.5 for s in c_sentiments])) if c_sentiments else 0.5
        avg_rating = float(np.mean(c_ratings)) if c_ratings else 0.0
        avg_votes = float(np.mean(c_votes)) if c_votes else 0.0

        # 计算距离聚类中心最近的代表性评论 (余弦相似度最高)
        center = km.cluster_centers_[c]
        c_vecs = normalized_vectors[c_indices]
        sims = np.dot(c_vecs, center)
        best_idx_in_c = np.argmax(sims)
        best_global_idx = c_indices[best_idx_in_c]

        # 提取当前簇 TF-IDF 关键词
        top_keywords = []
        if tfidf_matrix is not None and feature_names.size > 0:
            cluster_tfidf_mean = np.asarray(tfidf_matrix[c_indices].mean(axis=0)).flatten()
            top_kw_indices = cluster_tfidf_mean.argsort()[::-1][:6]
            top_keywords = feature_names[top_kw_indices].tolist()

        clusters_info.append({
            "cluster_id": c,
            "size": c_size,
            "proportion": round(c_size / total_comments, 4),
            "avg_sentiment": round(avg_sentiment, 4),
            "positive_ratio": round(pos_ratio, 4),
            "avg_rating": round(avg_rating, 2),
            "avg_votes": round(avg_votes, 2),
            "top_keywords": top_keywords,
            "representative_comment": {
                "comment_id": cids[best_global_idx],
                "table": tbls[best_global_idx],
                "rating": ratings[best_global_idx],
                "votes": votes[best_global_idx],
                "sentiment_score": round(sentiments[best_global_idx], 4) if sentiments[best_global_idx] is not None else None,
                "content": contents[best_global_idx][:200]
            }
        })

    # 按簇规模降序排列
    clusters_info.sort(key=lambda x: x["size"], reverse=True)

    summary = {
        "movie_name": movie_name,
        "total_comments": total_comments,
        "n_clusters": n_clusters,
        "clusters": clusters_info
    }

    # 打印前 5 大簇
    print(f"\n《{movie_name}》规模前 5 大聚类主题:")
    for rank, cl in enumerate(clusters_info[:5], 1):
        kw_str = "、".join(cl["top_keywords"][:4])
        print(f"  [{rank}] 簇ID {cl['cluster_id']:02d}: {cl['size']} 条 ({cl['proportion']*100:.1f}%) | "
              f"正向率: {cl['positive_ratio']*100:.1f}% | 均分: {cl['avg_rating']}★ | 关键词: {kw_str}")

    return summary


def main():
    all_results = {}
    for movie in TARGET_MOVIES:
        res = process_movie_kmeans(movie, n_clusters=20)
        if res:
            all_results[movie] = res

    # 写入 JSON 结果
    json_path = OUTPUTS_DIR / "cluster_analysis.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)
    print(f"\n[+] 全量 KMeans 聚类分析报告已保存至: {json_path}")


if __name__ == "__main__":
    main()
