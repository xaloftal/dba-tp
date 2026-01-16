import argparse
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt

try:
    import seaborn as sns

    sns.set(style="whitegrid")
except Exception:
    sns = None


def size_to_mb(x):
    if pd.isna(x):
        return None
    s = str(x).strip().lower()
    if s.endswith("mb"):
        return float(s[:-2])
    if s.endswith("gb"):
        return float(s[:-2]) * 1024.0
    if s.endswith("kb"):
        return float(s[:-2]) / 1024.0
    try:
        return float(s)
    except Exception:
        return None


def process_file(csv_path: Path):
    df = pd.read_csv(csv_path)
    
    # Ignore runs with `run == 1` (these are to be excluded from analysis)
    if "run" in df.columns:
        df["run"] = pd.to_numeric(df["run"], errors="coerce")
        df = df[df["run"] != 1]
    # normalizar e converter colunas
    if "sb_value" in df.columns:
        df["sb_mb"] = df["sb_value"].apply(size_to_mb)
        df["sb_label"] = df["sb_value"].astype(str)
    else:
        df["sb_mb"] = df.get("shown_shared_buffers", "").apply(size_to_mb)
        df["sb_label"] = df.get("shown_shared_buffers", df["sb_mb"]).astype(str)

    if "work_mem_mb" in df.columns:
        df["work_mem_mb"] = pd.to_numeric(df["work_mem_mb"], errors="coerce")
    else:
        df["work_mem_mb"] = df.get("shown_work_mem", "").astype(str).apply(size_to_mb)

    for col in ("planning_time_ms", "execution_time_ms"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    grp = (
        df.groupby(["sb_label", "sb_mb", "work_mem_mb"], dropna=False)
        .agg(
            planning_time_ms_mean=("planning_time_ms", "mean"),
            execution_time_ms_mean=("execution_time_ms", "mean"),
            runs_count=("run", "count"),
        )
        .reset_index()
        .sort_values(["sb_mb", "work_mem_mb"])
    )

    out_dir = csv_path.parent
    stem = csv_path.stem
    out_csv = out_dir / f"averages_{stem}.csv"
    grp.to_csv(out_csv, index=False)

    # criar pasta de plots por ficheiro
    plots_dir = out_dir / "plots" / stem
    plots_dir.mkdir(parents=True, exist_ok=True)

    # subplots lado a lado (1x3)
    fig, axes = plt.subplots(nrows=1, ncols=3, figsize=(18, 6), constrained_layout=True)

    # 1) execution_time vs work_mem, linhas por sb
    ax = axes[0]
    for sb_lbl, sub in grp.groupby("sb_label"):
        sub = sub.sort_values("work_mem_mb")
        ax.plot(
            sub["work_mem_mb"],
            sub["execution_time_ms_mean"],
            marker="o",
            label=sb_lbl,
        )
    ax.set_xlabel("work_mem (MB)")
    ax.set_ylabel("execution_time_ms (média)")
    ax.set_title("Execution time média por work_mem — linhas por shared_buffers")
    ax.legend(title="shared_buffers", fontsize=8)

    # 2) execution_time vs sb, linhas por work_mem
    ax = axes[1]
    for wm, sub in grp.groupby("work_mem_mb"):
        sub = sub.sort_values("sb_mb")
        label = f"{int(wm)} MB" if pd.notna(wm) else str(wm)
        ax.plot(
            sub["sb_mb"],
            sub["execution_time_ms_mean"],
            marker="o",
            label=label,
        )
    ax.set_xlabel("shared_buffers (MB)")
    ax.set_ylabel("execution_time_ms (média)")
    ax.set_title("Execution time média por shared_buffers — linhas por work_mem")
    ax.legend(title="work_mem", fontsize=8)

    # 3) planning_time vs work_mem por sb (se aplicável)
    ax = axes[2]
    if "planning_time_ms_mean" in grp.columns:
        for sb_lbl, sub in grp.groupby("sb_label"):
            sub = sub.sort_values("work_mem_mb")
            ax.plot(
                sub["work_mem_mb"],
                sub["planning_time_ms_mean"],
                marker="o",
                label=sb_lbl,
            )
        ax.set_xlabel("work_mem (MB)")
        ax.set_ylabel("planning_time_ms (média)")
        ax.set_title("Planning time média por work_mem — linhas por shared_buffers")
        ax.legend(title="shared_buffers", fontsize=8)
    else:
        ax.axis("off")

    plot_path = plots_dir / f"{stem}_summary.png"
    fig.savefig(plot_path, dpi=150, bbox_inches="tight")
    plt.close(fig)

    print(f"{csv_path.name}: médias -> {out_csv.name}, gráfico -> {plot_path.relative_to(out_dir)}")


def gather_csvs(paths):
    files = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            files.extend(sorted([f for f in p.glob("*.csv") if not f.name.startswith("averages_")]))
        elif p.is_file() and p.suffix.lower() == ".csv":
            if not p.name.startswith("averages_"):
                files.append(p)
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Calcular médias e gerar gráficos para cada CSV")
    parser.add_argument("paths", nargs="*", default=["results"], help="Ficheiro(s) CSV ou directório(s) contendo CSVs")
    args = parser.parse_args()

    csv_files = gather_csvs(args.paths)
    if not csv_files:
        raise SystemExit("Nenhum ficheiro CSV encontrado nos caminhos fornecidos.")

    for f in csv_files:
        process_file(Path(f))