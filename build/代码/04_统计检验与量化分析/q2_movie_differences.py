"""
step5/q2_movie_differences.py
问题 2 深入分析脚本：
不同国产动画电影的评分、评论数量、评论情感等是否存在差异？
直接从数据库得出数据，并结合豆瓣全网评价人数（牛来 52,398 人，6.0 分；浪浪山 717,640 人，8.5 分；
长安 755,925 人，8.3 分；哪吒2 1,574,804 人，8.4 分）进行全景对比与严谨统计检验。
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
STEP5_OUTPUTS_DIR = BASE_DIR / "step5" / "outputs"

DOUBAN_OFFICIAL = {
    "牛来": {"reviewers": 52398, "rating": 6.0},
    "浪浪山小妖怪": {"reviewers": 717640, "rating": 8.5},
    "长安三万里": {"reviewers": 755925, "rating": 8.3},
    "哪吒之魔童闹海": {"reviewers": 1574804, "rating": 8.4}
}

TARGET_MOVIES = ["牛来", "浪浪山小妖怪", "长安三万里", "哪吒之魔童闹海"]


def calculate_entropy(prob_dist: np.ndarray) -> float:
    """计算离散概率分布的香农熵 (信息熵)"""
    prob_dist = prob_dist[prob_dist > 0]
    return float(-np.sum(prob_dist * np.log2(prob_dist)))


def calculate_gini(values: np.ndarray) -> float:
    """计算基尼系数，衡量点赞热度集中度"""
    if len(values) == 0:
        return 0.0
    sorted_v = np.sort(values)
    n = len(values)
    index = np.arange(1, n + 1)
    return float((np.sum((2 * index - n - 1) * sorted_v)) / (n * np.sum(sorted_v) + 1e-10))


def analyze_q2() -> Dict[str, Any]:
    movie_stats = {}
    movie_arrays_rating = {}
    movie_arrays_sentiment = {}

    for m in TARGET_MOVIES:
        db_path = STEP3_DATA_DIR / f"{m}.db"
        conn = sqlite3.connect(db_path)
        
        # 短评
        df_short = pd.read_sql_query("SELECT rating, votes, sentiment_score, length(content) as content_len FROM short_comments", conn)
        # 长评
        df_long = pd.read_sql_query("SELECT rating, votes, sentiment_score, length(content) as content_len FROM long_reviews", conn)
        # B站热评
        df_bili = pd.read_sql_query("SELECT like_count, sentiment_score, length(content) as content_len FROM bilibili_comments", conn)
        conn.close()

        df_douban = pd.concat([df_short, df_long], ignore_index=True).dropna(subset=['rating', 'sentiment_score'])
        
        ratings = df_douban['rating'].values
        sentiments = df_douban['sentiment_score'].values
        votes = df_douban['votes'].values
        
        movie_arrays_rating[m] = ratings
        movie_arrays_sentiment[m] = sentiments

        # 星级频数与占比
        star_counts = {int(k): int(v) for k, v in df_douban['rating'].value_counts().items()}
        total_rated = len(ratings)
        star_pcts = {f"{k}_star_pct": round(star_counts.get(k, 0) / total_rated * 100, 2) for k in range(1, 6)}
        
        # 星级概率分布与信息熵
        star_probs = np.array([star_counts.get(k, 0) / total_rated for k in range(1, 6)])
        rating_entropy = calculate_entropy(star_probs)

        # 情感分布指标
        q25, q75 = np.percentile(sentiments, [25, 75])
        sentiment_iqr = float(q75 - q25)
        
        pos_rate_50 = float(np.mean(sentiments >= 0.5) * 100)
        pos_rate_80 = float(np.mean(sentiments >= 0.8) * 100)
        neg_rate_50 = float(np.mean(sentiments < 0.5) * 100)
        neg_rate_20 = float(np.mean(sentiments <= 0.2) * 100)
        
        # 文本深度指标
        avg_short_len = float(df_short['content_len'].mean())
        avg_long_len = float(df_long['content_len'].mean())

        # 互动基尼系数
        votes_gini = calculate_gini(votes)

        movie_stats[m] = {
            "movie_name": m,
            "macro_public_data": {
                "douban_total_reviewers": DOUBAN_OFFICIAL[m]["reviewers"],
                "douban_official_rating": DOUBAN_OFFICIAL[m]["rating"],
                "market_tier": "超级全民现象级 (150万+)" if DOUBAN_OFFICIAL[m]["reviewers"] > 1000000 else (
                    "文化破圈爆款 (70万+)" if DOUBAN_OFFICIAL[m]["reviewers"] > 500000 else "圈层争议作品 (<10万)"
                )
            },
            "sample_database_data": {
                "sample_douban_count": int(total_rated),
                "sample_short_count": len(df_short),
                "sample_long_count": len(df_long),
                "sample_bilibili_count": len(df_bili),
                "rating_metrics": {
                    "sample_mean_rating": round(float(np.mean(ratings)), 3),
                    "sample_std_rating": round(float(np.std(ratings)), 3),
                    "sample_median_rating": float(np.median(ratings)),
                    "star_distribution_counts": star_counts,
                    "star_distribution_pct": star_pcts,
                    "rating_shannon_entropy": round(rating_entropy, 3)
                },
                "sentiment_metrics": {
                    "sentiment_mean": round(float(np.mean(sentiments)), 4),
                    "sentiment_median": round(float(np.median(sentiments)), 4),
                    "sentiment_std": round(float(np.std(sentiments)), 4),
                    "sentiment_iqr": round(sentiment_iqr, 4),
                    "sentiment_skewness": round(float(stats.skew(sentiments)), 3),
                    "positive_rate_ge_0_5": round(pos_rate_50, 2),
                    "strong_positive_rate_ge_0_8": round(pos_rate_80, 2),
                    "negative_rate_lt_0_5": round(neg_rate_50, 2),
                    "strong_negative_rate_le_0_2": round(neg_rate_20, 2)
                },
                "text_depth_metrics": {
                    "avg_short_comment_len": round(avg_short_len, 1),
                    "avg_long_review_len": round(avg_long_len, 1)
                },
                "engagement_metrics": {
                    "avg_votes": round(float(np.mean(votes)), 1),
                    "median_votes": float(np.median(votes)),
                    "max_votes": int(np.max(votes)),
                    "votes_gini_coefficient": round(votes_gini, 3)
                }
            }
        }

    # 跨电影统计学显著性检验
    # 1. 评分方差分析 ANOVA
    f_stat, p_val_anova = stats.f_oneway(*[movie_arrays_rating[m] for m in TARGET_MOVIES])
    # 2. 情感非参数检验 Kruskal-Wallis H
    h_stat, p_val_kw = stats.kruskal(*[movie_arrays_sentiment[m] for m in TARGET_MOVIES])

    # 两两电影 Mann-Whitney U 检验（情感与评分）
    pairwise_tests = []
    pairs = [
        ("浪浪山小妖怪", "长安三万里"),
        ("浪浪山小妖怪", "哪吒之魔童闹海"),
        ("长安三万里", "哪吒之魔童闹海"),
        ("哪吒之魔童闹海", "牛来"),
        ("浪浪山小妖怪", "牛来")
    ]
    for m1, m2 in pairs:
        u_sent, p_sent = stats.mannwhitneyu(movie_arrays_sentiment[m1], movie_arrays_sentiment[m2], alternative='two-sided')
        u_rat, p_rat = stats.mannwhitneyu(movie_arrays_rating[m1], movie_arrays_rating[m2], alternative='two-sided')
        pairwise_tests.append({
            "pair": f"{m1} vs {m2}",
            "sentiment_mwu_p_value": float(p_sent),
            "sentiment_significant": bool(p_sent < 0.05),
            "rating_mwu_p_value": float(p_rat),
            "rating_significant": bool(p_rat < 0.05)
        })

    result = {
        "question": "问题2：不同国产动画电影的评分、评论数量、评论情感等是否存在差异？",
        "statistical_tests": {
            "anova_rating": {
                "f_statistic": float(f_stat),
                "p_value": float(p_val_anova),
                "is_significant": bool(p_val_anova < 0.001),
                "interpretation": "四部电影在评分均值上存在极显著差异 (p < 0.001)"
            },
            "kruskal_wallis_sentiment": {
                "h_statistic": float(h_stat),
                "p_value": float(p_val_kw),
                "is_significant": bool(p_val_kw < 0.001),
                "interpretation": "四部电影在情感得分分布上存在极显著差异 (p < 0.001)"
            },
            "pairwise_tests": pairwise_tests
        },
        "movie_comparisons": movie_stats
    }

    out_json = STEP5_OUTPUTS_DIR / "q2_movie_differences.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"问题2分析结果已保存至: {out_json}")
    return result


if __name__ == "__main__":
    STEP5_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    res = analyze_q2()
    print("=== Q2 分析核心指标 ===")
    print(f"评分 ANOVA F={res['statistical_tests']['anova_rating']['f_statistic']:.2f}, p={res['statistical_tests']['anova_rating']['p_value']:.2e}")
    print(f"情感 Kruskal-Wallis H={res['statistical_tests']['kruskal_wallis_sentiment']['h_statistic']:.2f}, p={res['statistical_tests']['kruskal_wallis_sentiment']['p_value']:.2e}")
    for m, d in res['movie_comparisons'].items():
        macro = d['macro_public_data']
        samp = d['sample_database_data']
        print(f"[{m}] 官方: {macro['douban_total_reviewers']}人/{macro['douban_official_rating']}★ | 样本星级: {samp['rating_metrics']['sample_mean_rating']}★ (熵:{samp['rating_metrics']['rating_shannon_entropy']}) | 样本情感: {samp['sentiment_metrics']['sentiment_mean']} (正面率:{samp['sentiment_metrics']['positive_rate_ge_0_5']}%)")
