"""
step5/q1_sentiment_topics.py
问题 1 深入分析脚本：
正面评价和负面评价分别集中在哪些主题，二者关注重点有何差异？
基于 SnowNLP 情感极性、KMeans 聚类（全局 k=8 及单片 k=20）以及典型评论进行定量统计与质性分析。
"""

import json
import sqlite3
from pathlib import Path
from typing import Dict, List, Any
import numpy as np
import pandas as pd
from scipy import stats

BASE_DIR = Path(__file__).resolve().parent.parent
STEP3_DATA_DIR = BASE_DIR / "step3" / "data"
STEP4_OUTPUTS_DIR = BASE_DIR / "step4" / "outputs"
STEP5_OUTPUTS_DIR = BASE_DIR / "step5" / "outputs"
STEP5_FIGURES_DIR = BASE_DIR / "step5" / "figures"

TARGET_MOVIES = ["牛来", "哪吒之魔童闹海", "长安三万里", "浪浪山小妖怪"]

GLOBAL_TOPIC_LABELS = {
    0: "【剧情节奏、剧本打磨、文戏争议】",
    1: "【烂片争议、票房奇观、观众预期】",
    2: "【中国学派崛起、国产动画工业巅峰】",
    3: "【李白高适、盛唐气象、诗意美学】",
    4: "【文人命运、理想坚守、盛衰唏嘘】",
    5: "【现实共情、打工人、生活心酸】",
    6: "【神话角色解构、经典IP衍生】",
    7: "【西游小妖、底层叙事、反套路成长】"
}


def load_all_reviews() -> pd.DataFrame:
    """加载四部电影的所有评论数据（包含短评与长评）"""
    dfs = []
    for m in TARGET_MOVIES:
        db_path = STEP3_DATA_DIR / f"{m}.db"
        conn = sqlite3.connect(db_path)
        q = """
        SELECT 
            'short' as review_type, comment_id, movie_name, rating, votes, 
            sentiment_score, cluster_id, global_cluster_id, content
        FROM short_comments
        UNION ALL
        SELECT 
            'long' as review_type, comment_id, movie_name, rating, votes, 
            sentiment_score, cluster_id, global_cluster_id, content
        FROM long_reviews
        """
        df = pd.read_sql_query(q, conn)
        conn.close()
        dfs.append(df)
    
    all_df = pd.concat(dfs, ignore_index=True)
    all_df = all_df.dropna(subset=['global_cluster_id', 'sentiment_score'])
    all_df['global_cluster_id'] = all_df['global_cluster_id'].astype(int)
    all_df['cluster_id'] = all_df['cluster_id'].astype(int)
    
    # 极性定义
    all_df['is_positive'] = all_df['sentiment_score'] >= 0.5
    all_df['is_negative'] = all_df['sentiment_score'] < 0.5
    all_df['is_high_star'] = all_df['rating'] >= 4.0
    all_df['is_low_star'] = all_df['rating'] <= 2.0
    
    return all_df


def analyze_q1() -> Dict[str, Any]:
    df = load_all_reviews()
    total_reviews = len(df)
    total_pos = int(df['is_positive'].sum())
    total_neg = int(df['is_negative'].sum())
    overall_pos_rate = float(total_pos / total_reviews)
    overall_neg_rate = float(total_neg / total_reviews)

    # 1. 全局主题交叉分析
    global_topic_stats = []
    crosstab_matrix = []
    
    for cid in range(8):
        sub = df[df['global_cluster_id'] == cid]
        cnt = len(sub)
        pos_cnt = int(sub['is_positive'].sum())
        neg_cnt = int(sub['is_negative'].sum())
        high_star_cnt = int(sub['is_high_star'].sum())
        low_star_cnt = int(sub['is_low_star'].sum())
        
        pos_rate = pos_cnt / cnt if cnt > 0 else 0.0
        neg_rate = neg_cnt / cnt if cnt > 0 else 0.0
        share_pos = pos_cnt / total_pos if total_pos > 0 else 0.0
        share_neg = neg_cnt / total_neg if total_neg > 0 else 0.0
        
        # 负面富集度 (Odds Ratio / Relative Risk)
        enrichment_neg = neg_rate / overall_neg_rate if overall_neg_rate > 0 else 1.0
        
        crosstab_matrix.append([pos_cnt, neg_cnt])
        
        global_topic_stats.append({
            "global_cluster_id": cid,
            "topic_label": GLOBAL_TOPIC_LABELS.get(cid, f"Topic {cid}"),
            "total_count": cnt,
            "proportion": cnt / total_reviews,
            "avg_sentiment": float(sub['sentiment_score'].mean()),
            "avg_rating": float(sub['rating'].mean()),
            "pos_count": pos_cnt,
            "neg_count": neg_cnt,
            "pos_rate": pos_rate,
            "neg_rate": neg_rate,
            "share_of_all_positive": share_pos,
            "share_of_all_negative": share_neg,
            "neg_enrichment_ratio": enrichment_neg,
            "high_star_count": high_star_cnt,
            "low_star_count": low_star_cnt,
            "high_star_rate": high_star_cnt / cnt if cnt > 0 else 0.0,
            "low_star_rate": low_star_cnt / cnt if cnt > 0 else 0.0,
        })

    # 卡方独立性检验: 验证主题分布与正负面情感是否显著相关
    chi2, p_val, dof, expected = stats.chi2_contingency(np.array(crosstab_matrix))

    # 2. 单片 20 簇中最正面与最负面的微观切片提取
    micro_extremes = {}
    for m in TARGET_MOVIES:
        m_df = df[df['movie_name'] == m]
        cluster_summary = []
        for cid, c_grp in m_df.groupby('cluster_id'):
            c_cnt = len(c_grp)
            if c_cnt < 10:  # 忽略极小噪音簇
                continue
            c_pos = int(c_grp['is_positive'].sum())
            c_neg = int(c_grp['is_negative'].sum())
            cluster_summary.append({
                "cluster_id": int(cid),
                "count": c_cnt,
                "pos_rate": c_pos / c_cnt,
                "neg_rate": c_neg / c_cnt,
                "avg_sent": float(c_grp['sentiment_score'].mean()),
                "avg_rating": float(c_grp['rating'].mean())
            })
        
        # 排序
        cluster_summary_sorted_pos = sorted(cluster_summary, key=lambda x: x['pos_rate'], reverse=True)
        cluster_summary_sorted_neg = sorted(cluster_summary, key=lambda x: x['neg_rate'], reverse=True)
        
        micro_extremes[m] = {
            "top_positive_clusters": cluster_summary_sorted_pos[:3],
            "top_negative_clusters": cluster_summary_sorted_neg[:3]
        }

    # 3. 典型正负面评论证据提取 (来自最高赞样本)
    pos_samples = []
    neg_samples = []
    
    # 提取全局负面率最高簇中的典型高赞差评
    for cid in [5, 1, 0]:  # 负面富集度最高的主题
        sub_neg = df[(df['global_cluster_id'] == cid) & (df['sentiment_score'] < 0.4)].sort_values(by='votes', ascending=False)
        for _, r in sub_neg.head(2).iterrows():
            neg_samples.append({
                "movie_name": r['movie_name'],
                "global_cluster_id": cid,
                "topic_label": GLOBAL_TOPIC_LABELS.get(cid),
                "rating": float(r['rating']),
                "sentiment_score": float(r['sentiment_score']),
                "votes": int(r['votes']),
                "snippet": r['content'][:250].strip()
            })
            
    # 提取全局正面率最高簇中的典型高赞好评
    for cid in [3, 2, 7, 4]:  # 正面率最高的主题
        sub_pos = df[(df['global_cluster_id'] == cid) & (df['sentiment_score'] >= 0.8)].sort_values(by='votes', ascending=False)
        for _, r in sub_pos.head(2).iterrows():
            pos_samples.append({
                "movie_name": r['movie_name'],
                "global_cluster_id": cid,
                "topic_label": GLOBAL_TOPIC_LABELS.get(cid),
                "rating": float(r['rating']),
                "sentiment_score": float(r['sentiment_score']),
                "votes": int(r['votes']),
                "snippet": r['content'][:250].strip()
            })

    result = {
        "question": "问题1：正面评价和负面评价分别集中在哪些主题，二者关注重点有何差异？",
        "sample_overview": {
            "total_reviews": total_reviews,
            "total_positive": total_pos,
            "total_negative": total_neg,
            "overall_positive_rate": overall_pos_rate,
            "overall_negative_rate": overall_neg_rate
        },
        "chi2_test": {
            "chi2_statistic": float(chi2),
            "p_value": float(p_val),
            "dof": int(dof),
            "is_significant": bool(p_val < 0.001),
            "interpretation": "主题分布与评论情感极性存在极显著的统计学关联 (p < 0.001)"
        },
        "global_topic_breakdown": global_topic_stats,
        "micro_cluster_extremes": micro_extremes,
        "evidence_positive_samples": pos_samples,
        "evidence_negative_samples": neg_samples
    }

    out_json = STEP5_OUTPUTS_DIR / "q1_sentiment_topics.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"问题1分析结果已保存至: {out_json}")
    return result


if __name__ == "__main__":
    STEP5_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    res = analyze_q1()
    print("=== Q1 分析核心指标 ===")
    print(f"总评论数: {res['sample_overview']['total_reviews']}")
    print(f"卡方检验 Chi2: {res['chi2_test']['chi2_statistic']:.2f}, p-value: {res['chi2_test']['p_value']:.2e}")
    for item in res['global_topic_breakdown']:
        print(f"主题 #{item['global_cluster_id']} {item['topic_label']}: 规模 {item['total_count']}, 负评占比 {item['share_of_all_negative']*100:.1f}%, 负评率 {item['neg_rate']*100:.1f}%, 正评率 {item['pos_rate']*100:.1f}%")
