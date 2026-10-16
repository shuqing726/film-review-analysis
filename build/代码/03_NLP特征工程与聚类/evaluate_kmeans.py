"""
step4/evaluate_kmeans.py
对四部电影的评论向量进行系统性 KMeans 聚类质量评估：
1. 遍历不同簇数 k (例如 k = 3 到 25)
2. 计算核心评估指标：
   - 轮廓系数 (Silhouette Score，-1~1，越高越好)
   - Calinski-Harabasz 指数 (CH 方差比率，越高越好)
   - Davies-Bouldin 指数 (DB 指数，越低越好)
   - 簇内误差平方和 (Inertia / SSE，肘部法则)
3. 评估 k=20 时的聚类表现（簇大小均衡度、离散度）
4. 输出评估图表 step4/figures/kmeans_evaluation_metrics.png 与 JSON 评估报告
"""

import json
import sqlite3
from pathlib import Path
from typing import Dict, List, Tuple
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import calinski_harabasz_score, davies_bouldin_score, silhouette_score

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['Noto Sans CJK SC', 'WenQuanYi Micro Hei', 'DejaVu Sans', 'sans-serif']
plt.rcParams['axes.unicode_minus'] = False

BASE_DIR = Path(__file__).resolve().parent.parent
STEP3_DATA_DIR = BASE_DIR / "step3" / "data"
FIGURES_DIR = BASE_DIR / "step4" / "figures"
OUTPUTS_DIR = BASE_DIR / "step4" / "outputs"
FIGURES_DIR.mkdir(parents=True, exist_ok=True)
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

TARGET_MOVIES = [
    "牛来",
    "哪吒之魔童闹海",
    "长安三万里",
    "浪浪山小妖怪"
]

# 测试的 k 范围：覆盖 3 到 25，步长为 1，重点观察 k=20 及潜在最佳拐点
K_VALUES = list(range(3, 26))


def load_vectors(movie_name: str) -> np.ndarray:
    """加载单部电影所有已计算的评论向量并进行 L2 归一化"""
    conn = sqlite3.connect(STEP3_DATA_DIR / f"{movie_name}.db")
    query = """
    SELECT embedding FROM short_comments WHERE embedding IS NOT NULL
    UNION ALL
    SELECT embedding FROM long_reviews WHERE embedding IS NOT NULL;
    """
    rows = conn.execute(query).fetchall()
    conn.close()

    vectors = np.array([np.frombuffer(r[0], dtype=np.float32) for r in rows])
    # L2 归一化使欧氏聚类等价于余弦相似度聚类
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return vectors / norms


def evaluate_movie_kmeans(movie_name: str) -> Dict:
    print(f"\n{'='*25} 评估电影: 《{movie_name}》 KMeans 聚类表现 {'='*25}")
    X = load_vectors(movie_name)
    n_samples = len(X)
    print(f"[*] 样本总量: {n_samples} 条, 向量维度: {X.shape[1]}")

    results = []
    
    # 抽样计算轮廓系数以保证秒级完成 (样本量达 2000 时，抽样 1000 既准又极速)
    sample_size_sil = min(1000, n_samples)

    for k in K_VALUES:
        km = KMeans(n_clusters=k, random_state=42, n_init=5)
        labels = km.fit_predict(X)

        inertia = float(km.inertia_)
        sil = float(silhouette_score(X, labels, sample_size=sample_size_sil, random_state=42))
        ch = float(calinski_harabasz_score(X, labels))
        db = float(davies_bouldin_score(X, labels))

        # 统计簇规模均衡度
        counts = np.bincount(labels, minlength=k)
        min_c = int(np.min(counts))
        max_c = int(np.max(counts))
        std_c = float(np.std(counts))

        results.append({
            "k": k,
            "inertia": round(inertia, 2),
            "silhouette": round(sil, 4),
            "calinski_harabasz": round(ch, 2),
            "davies_bouldin": round(db, 4),
            "min_cluster_size": min_c,
            "max_cluster_size": max_c,
            "cluster_size_std": round(std_c, 2)
        })

    # 提取关键结论
    df_res = pd.DataFrame(results)
    best_sil_row = df_res.loc[df_res["silhouette"].idxmax()]
    best_ch_row = df_res.loc[df_res["calinski_harabasz"].idxmax()]
    best_db_row = df_res.loc[df_res["davies_bouldin"].idxmin()]
    k20_row = df_res.loc[df_res["k"] == 20].iloc[0]

    print(f"[*] 评估结果汇总:")
    print(f"  - 最高轮廓系数 (Silhouette): k={int(best_sil_row['k'])} (得分: {best_sil_row['silhouette']})")
    print(f"  - 最高 CH 方差比 (Calinski-Harabasz): k={int(best_ch_row['k'])} (得分: {best_ch_row['calinski_harabasz']})")
    print(f"  - 最优 DB 指数 (Davies-Bouldin，越低越好): k={int(best_db_row['k'])} (得分: {best_db_row['davies_bouldin']})")
    print(f"  - 当前设定值 k=20 表现: 轮廓系数={k20_row['silhouette']}, CH={k20_row['calinski_harabasz']}, DB={k20_row['davies_bouldin']}, 最小簇={int(k20_row['min_cluster_size'])}条, 最大簇={int(k20_row['max_cluster_size'])}条")

    return {
        "movie_name": movie_name,
        "n_samples": n_samples,
        "metrics_by_k": results,
        "best_by_silhouette": int(best_sil_row["k"]),
        "best_by_ch": int(best_ch_row["k"]),
        "best_by_db": int(best_db_row["k"]),
        "k_20_performance": k20_row.to_dict()
    }


def plot_evaluation_curves(all_evals: Dict[str, Dict]):
    """绘制四部电影的多指标随 k 变化曲线图"""
    print("\n[*] 正在绘制 KMeans 聚类评估多指标曲线图...")
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    axes = axes.flatten()

    colors = {
        "牛来": "#e74c3c",
        "哪吒之魔童闹海": "#e67e22",
        "长安三万里": "#3498db",
        "浪浪山小妖怪": "#2ecc71"
    }

    for ax, movie in zip(axes, TARGET_MOVIES):
        data = all_evals[movie]["metrics_by_k"]
        ks = [d["k"] for d in data]
        sils = [d["silhouette"] for d in data]
        dbs = [d["davies_bouldin"] for d in data]
        inertias = [d["inertia"] for d in data]

        # 双 Y 轴绘制：左轴为轮廓系数与 DB 指数，右轴为 Inertia (肘部)
        ax_twin = ax.twinx()

        # 轮廓系数
        l1 = ax.plot(ks, sils, color=colors[movie], marker='o', linewidth=2.2, label='轮廓系数 (Silhouette, 越高越好)')
        # DB 指数
        l2 = ax.plot(ks, dbs, color='#9b59b6', linestyle='--', marker='s', linewidth=1.8, label='DB 指数 (Davies-Bouldin, 越低越好)')
        # 肘部 Inertia
        l3 = ax_twin.plot(ks, inertias, color='#7f8c8d', linestyle=':', marker='^', alpha=0.7, label='Inertia (SSE 误差平方和, 肘部)')

        # 高亮标记 k=20
        k20_sil = [d["silhouette"] for d in data if d["k"] == 20][0]
        ax.axvline(20, color='red', linestyle='-.', linewidth=1.5, alpha=0.8)
        ax.scatter([20], [k20_sil], color='red', s=120, zorder=6)
        ax.annotate(f"当前 k=20\n(Sil: {k20_sil:.3f})", xy=(20, k20_sil),
                    xytext=(20 + 0.8, k20_sil - 0.015),
                    fontsize=9, fontweight='bold',
                    bbox=dict(boxstyle="round,pad=0.2", fc="yellow", alpha=0.6))

        ax.set_title(f"《{movie}》KMeans 聚类指标随簇数 k 变化曲线", fontsize=13, fontweight='bold')
        ax.set_xlabel("聚类簇数 k", fontsize=11)
        ax.set_ylabel("轮廓系数 / DB 指数", fontsize=11)
        ax_twin.set_ylabel("Inertia 误差平方和", fontsize=11, color='#7f8c8d')
        ax.set_xticks(range(4, 26, 2))
        ax.grid(True, linestyle='--', alpha=0.5)

        # 合并图例
        lines = l1 + l2 + l3
        labels = [l.get_label() for l in lines]
        ax.legend(lines, labels, loc='center right', fontsize=9, framealpha=0.9)

    plt.suptitle("四部国产动画电影 语义向量 KMeans 聚类质量评估曲线图 (k=3 ~ 25)", fontsize=16, fontweight='bold', y=0.99)
    plt.tight_layout()
    out_file = FIGURES_DIR / "kmeans_evaluation_metrics.png"
    plt.savefig(out_file, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"[+] 评估图表已保存至: {out_file}")


def main():
    all_evals = {}
    for movie in TARGET_MOVIES:
        all_evals[movie] = evaluate_movie_kmeans(movie)

    # 导出评估 JSON 结果
    json_path = OUTPUTS_DIR / "kmeans_evaluation.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(all_evals, f, ensure_ascii=False, indent=2)
    print(f"\n[+] 全量评估数据已保存至: {json_path}")

    # 绘制评估图表
    plot_evaluation_curves(all_evals)


if __name__ == "__main__":
    main()
