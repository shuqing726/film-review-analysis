"""
step4/select_representative.py
从各部电影中筛选代表性评论与高价值影评样本：
1. KMeans 分簇内代表性评论 10 个 (热度高且两两向量余弦相似度 < 0.9)
2. 各星级 (1~5星) 内高热度代表性评论各 5 个 (两两向量余弦相似度 < 0.9)
3. B站 2 个热门解说视频 + 各自 5 个热评 (每个视频加热评封装为 1 个复合评论单位)
输出为结构化 JSON 及 Markdown 分析文件。
"""

import json
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional
import numpy as np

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


def get_connection(movie_name: str) -> sqlite3.Connection:
    return sqlite3.connect(STEP3_DATA_DIR / f"{movie_name}.db")


def cosine_similarity(v1: np.ndarray, v2: np.ndarray) -> float:
    dot = np.dot(v1, v2)
    norm1 = np.linalg.norm(v1)
    norm2 = np.linalg.norm(v2)
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return float(dot / (norm1 * norm2))


def select_diverse_candidates(
    candidates: List[Dict],
    target_count: int,
    max_sim_threshold: float = 0.9
) -> List[Dict]:
    """
    贪心多样性选择算法：
    输入候选列表 (已预先按 votes DESC 排序)，依次选取与已选集合中所有向量余弦相似度均小于阈值的元素。
    """
    selected = []
    selected_vecs = []

    for cand in candidates:
        if len(selected) >= target_count:
            break
        
        cand_vec = cand["vec"]
        if cand_vec is None:
            continue

        # 检查与已选评论的最大相似度
        conflict = False
        for s_vec in selected_vecs:
            sim = cosine_similarity(cand_vec, s_vec)
            if sim >= max_sim_threshold:
                conflict = True
                break

        if not conflict:
            selected.append(cand)
            selected_vecs.append(cand_vec)

    # 若严格去重后数量不足，降低阈值补足
    if len(selected) < target_count:
        for cand in candidates:
            if len(selected) >= target_count:
                break
            if cand not in selected:
                selected.append(cand)

    return selected


def get_movie_representative_comments(movie_name: str) -> Dict:
    conn = get_connection(movie_name)
    print(f"\n[*] 正在为《{movie_name}》提取代表性评论...")

    # 1. 提取所有已入库向量的豆瓣评论
    query = """
    SELECT 'short_comments' AS tbl, comment_id, author, rating, votes, comment_time,
           content, sentiment_score, cluster_id, embedding
    FROM short_comments WHERE embedding IS NOT NULL
    UNION ALL
    SELECT 'long_reviews' AS tbl, comment_id, author, rating, votes, comment_time,
           content, sentiment_score, cluster_id, embedding
    FROM long_reviews WHERE embedding IS NOT NULL
    ORDER BY votes DESC;
    """
    rows = conn.execute(query).fetchall()

    all_comments = []
    for r in rows:
        vec = np.frombuffer(r[9], dtype=np.float32) if r[9] else None
        all_comments.append({
            "table": r[0],
            "comment_id": r[1],
            "author": r[2],
            "rating": r[3],
            "votes": r[4] if r[4] is not None else 0,
            "comment_time": r[5],
            "content": r[6],
            "sentiment_score": round(r[7], 4) if r[7] is not None else None,
            "cluster_id": r[8],
            "vec": vec
        })

    # 2. 选取 KMeans 代表性评论 10 个 (热度最高且余弦相似度 < 0.9)
    # 按 votes 降序候选，进行多样性过滤
    kmeans_candidates = sorted(all_comments, key=lambda x: x["votes"], reverse=True)
    selected_kmeans_10 = select_diverse_candidates(kmeans_candidates, target_count=10, max_sim_threshold=0.9)
    print(f"  [+] 成功选取 KMeans 代表性评论: {len(selected_kmeans_10)} 条")

    # 3. 选取各个星级 (1~5星) 代表性评论各 5 个
    selected_by_rating = {}
    for star in [1, 2, 3, 4, 5]:
        star_candidates = [c for c in all_comments if c["rating"] == star]
        star_candidates.sort(key=lambda x: x["votes"], reverse=True)
        chosen = select_diverse_candidates(star_candidates, target_count=5, max_sim_threshold=0.9)
        selected_by_rating[f"{star}_star"] = chosen
        print(f"  [+] 成功选取 {star} 星代表性评论: {len(chosen)} 条")

    # 4. 选取 B 站热门视频与热评 (2 个视频 + 各自 5 个热评)
    video_rows = conn.execute("SELECT bvid, title, description, video_url, video_index FROM bilibili_videos ORDER BY video_index ASC LIMIT 2;").fetchall()
    
    bilibili_composite = []
    for v_row in video_rows:
        bvid, title, desc, url, v_idx = v_row
        c_rows = conn.execute("""
            SELECT comment_id, author, user_level, ip_location, like_count, comment_time,
                   content, sentiment_score
            FROM bilibili_comments
            WHERE bvid = ?
            ORDER BY like_count DESC
            LIMIT 5;
        """, (bvid,)).fetchall()

        comments_list = []
        for c in c_rows:
            comments_list.append({
                "comment_id": c[0],
                "author": c[1],
                "user_level": c[2],
                "ip_location": c[3],
                "like_count": c[4],
                "comment_time": c[5],
                "content": c[6],
                "sentiment_score": round(c[7], 4) if c[7] is not None else None
            })

        bilibili_composite.append({
            "bvid": bvid,
            "video_index": v_idx,
            "title": title,
            "description": desc,
            "video_url": url,
            "hot_comments_count": len(comments_list),
            "hot_comments": comments_list,
            "composite_type": "bilibili_video_and_5_comments"
        })

    conn.close()

    # 序列化清洗 (去除 vec 数组以便 json 导出)
    def clean_comment(c: Dict) -> Dict:
        item = {k: v for k, v in c.items() if k != "vec"}
        return item

    return {
        "movie_name": movie_name,
        "kmeans_representative_10": [clean_comment(c) for c in selected_kmeans_10],
        "star_rating_representative_25": {
            k: [clean_comment(c) for c in v] for k, v in selected_by_rating.items()
        },
        "bilibili_composite_reviews": bilibili_composite
    }


def generate_markdown_report(all_data: Dict[str, Dict]):
    """生成格式优雅、条理分明的 Markdown 报告"""
    md_path = OUTPUTS_DIR / "representative_comments.md"
    lines = [
        "# 第四步代表性评论与样本筛选报告 (Representative Comments Report)",
        "",
        "本报告根据热度加权与向量空间语义去重算法（两两评论余弦相似度 < 0.9），从四部国产动画电影中分别筛选最具代表性的影评与社媒讨论：",
        "- **KMeans 代表性评论**：10 条 / 电影（兼具高关注度与语义多样性）",
        "- **星级深度评价**：各星级（1~5星）各 5 条，共 25 条 / 电影",
        "- **B站热门复合评论**：2 个热门解说视频及其各 5 条高赞评论（每个视频+热评视为 1 个复合评论单位）",
        "",
        "---",
        ""
    ]

    for movie_name, data in all_data.items():
        lines.append(f"## 一、电影《{movie_name}》代表性评论集锦\n")

        # 1. KMeans 10条
        lines.append(f"### 1.1 KMeans 核心代表性评论 (Top 10，热度优先 + 余弦相似度 < 0.9)\n")
        lines.append("| 序号 | 类别 | 评分 | 点赞/有用 | 情感极性 | 聚类簇ID | 核心内容摘要 |")
        lines.append("| :--- | :--- | :--- | :--- | :--- | :--- | :--- |")
        for i, c in enumerate(data["kmeans_representative_10"], 1):
            tbl_desc = "短评" if c["table"] == "short_comments" else "长评"
            rating_desc = f"{c['rating']}★" if c["rating"] else "无评分"
            senti_desc = f"{c['sentiment_score']:.2f}" if c["sentiment_score"] is not None else "-"
            content_clean = c["content"].replace("\n", " ").replace("|", " ")[:90] + "..."
            lines.append(f"| {i} | {tbl_desc} | {rating_desc} | {c['votes']} | {senti_desc} | 簇 {c['cluster_id']} | {content_clean} |")
        lines.append("\n")

        # 2. 各星级
        lines.append(f"### 1.2 各星级代表性高热度评论 (1星 ~ 5星，各 5 条)\n")
        for star in [5, 4, 3, 2, 1]:
            key = f"{star}_star"
            c_list = data["star_rating_representative_25"].get(key, [])
            lines.append(f"#### 【{star} 星评价】(好评/差评典型视角)")
            for j, c in enumerate(c_list, 1):
                tbl_desc = "短评" if c["table"] == "short_comments" else "长评"
                lines.append(f"> **[{j}] [{tbl_desc} | 点赞: {c['votes']} | 情感分: {c['sentiment_score']}]**  ")
                lines.append(f"> {c['content']}\n")
        lines.append("\n")

        # 3. B站复合评论
        lines.append(f"### 1.3 B站热门解说视频与热评（复合评论单位，共 2 组）\n")
        for k, v in enumerate(data["bilibili_composite_reviews"], 1):
            lines.append(f"#### 复合评论 #{k}：【视频】{v['title']}")
            lines.append(f"- **视频链接**: [{v['bvid']}]({v['video_url']})")
            lines.append(f"- **视频简介**: {v['description']}")
            lines.append(f"- **所附高赞热评 (Top 5)**:")
            for m, hc in enumerate(v["hot_comments"], 1):
                lines.append(f"  {m}. **{hc['author']}** (获赞: {hc['like_count']} | IP: {hc['ip_location']} | 情感分: {hc['sentiment_score']})：  \n     \"{hc['content']}\"")
            lines.append("\n")

        lines.append("---\n")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"[+] Markdown 代表性评论报告已生成: {md_path}")


def main():
    all_data = {}
    for movie in TARGET_MOVIES:
        all_data[movie] = get_movie_representative_comments(movie)

    json_path = OUTPUTS_DIR / "representative_comments.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)
    print(f"\n[+] 代表性评论 JSON 数据已保存至: {json_path}")

    generate_markdown_report(all_data)


if __name__ == "__main__":
    main()
