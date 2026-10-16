"""
step4/run_all.py
第四步数据处理与特征工程一键主流水线：
1. compute_features.py (Jina v5 Nano 向量化 + SnowNLP 情感极性)
2. run_kmeans.py (KMeans k=20 聚类与主题提取)
3. select_representative.py (代表性评论与样本筛选)
4. visualize.py (生成全部 5 幅专业数据可视化图表)
"""

import subprocess
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STEP4_DIR = BASE_DIR / "step4"


def run_command(desc: str, cmd: list):
    print(f"\n{'='*70}")
    print(f"[*] 执行阶段: {desc}")
    print(f"[*] 执行命令: {' '.join(cmd)}")
    print(f"{'='*70}")
    t0 = time.time()
    res = subprocess.run(cmd)
    t1 = time.time()
    if res.returncode != 0:
        print(f"[!] 阶段 [{desc}] 执行失败 (返回码: {res.returncode})")
        sys.exit(res.returncode)
    print(f"[+] 阶段 [{desc}] 顺利完成，耗时 {t1-t0:.2f} 秒\n")


def main():
    print("="*70)
    print("      国产动画电影影评分析 - 第四步数据特征处理与可视化流水线")
    print("="*70)

    # 1. 特征计算 (若已计算则自动跳过已完成项，支持断点恢复)
    run_command("Jina v5 Nano 向量化与 SnowNLP 情感计算", [
        "uv", "run", "python", str(STEP4_DIR / "compute_features.py"),
        "--threads", "10",
        "--batch-size", "32"
    ])

    # 2. KMeans 聚类 (k=20)
    run_command("KMeans 聚类 (k=20) 与主题提取", [
        "uv", "run", "python", str(STEP4_DIR / "run_kmeans.py")
    ])

    # 3. 代表性评论与样本筛选
    run_command("代表性评论筛选 (高热度 + 余弦多样性 < 0.9 + B站复合评论)", [
        "uv", "run", "python", str(STEP4_DIR / "select_representative.py")
    ])

    # 4. 数据可视化
    run_command("五维数据可视化图表绘制与导出", [
        "uv", "run", "python", str(STEP4_DIR / "visualize.py")
    ])

    print("="*70)
    print("[+] 第四步全部处理任务已圆满完成！")
    print("="*70)


if __name__ == "__main__":
    main()
