#!/usr/bin/env python3
"""
analyze_transactional.py - Análise de Resultados de Benchmark Transacional

Este script processa o CSV gerado por run_transactional_benchmark.sh e calcula
estatísticas agregadas (média, mediana, desvio padrão, min, max) para as métricas
transacionais, agrupando por shared_buffers e work_mem.

Uso:
    python3 analyze_transactional.py <input_csv> [--output <output_csv>]

Exemplo:
    python3 analyze_transactional.py results/transactional_sb_wm_matrix.csv --output results/transactional_analysis.csv
"""

import argparse
import pandas as pd
import sys
from pathlib import Path
import matplotlib.pyplot as plt

try:
    import seaborn as sns
    sns.set(style="whitegrid")
except Exception:
    sns = None


def generate_plots(result: pd.DataFrame, input_csv: str):
    """
    Gera plots de análise dos resultados do benchmark transacional.
    
    Args:
        result: DataFrame com estatísticas agregadas
        input_csv: Caminho do CSV de entrada (para determinar pasta de output)
    """
    input_path = Path(input_csv)
    plots_dir = input_path.parent / "plots" / input_path.stem
    plots_dir.mkdir(parents=True, exist_ok=True)
    
    # Converter shared_buffers para valor numérico (MB) para ordenação
    def sb_to_mb(x):
        s = str(x).strip().upper()
        if s.endswith('MB'):
            return float(s[:-2])
        elif s.endswith('GB'):
            return float(s[:-2]) * 1024
        elif s.endswith('KB'):
            return float(s[:-2]) / 1024
        try:
            return float(s)
        except:
            return 0
    
    result['sb_mb'] = result['shared_buffers'].apply(sb_to_mb)
    result_sorted = result.sort_values(['sb_mb', 'work_mem_mb'])
    
    # Plot 1: Throughput vs work_mem (linhas por shared_buffers)
    fig, axes = plt.subplots(nrows=2, ncols=2, figsize=(16, 12), constrained_layout=True)
    
    # 1.1) Throughput vs work_mem
    ax = axes[0, 0]
    for sb, sub in result_sorted.groupby('shared_buffers'):
        sub = sub.sort_values('work_mem_mb')
        if 'throughput_txn_s_mean' in sub.columns:
            ax.plot(
                sub['work_mem_mb'],
                sub['throughput_txn_s_mean'],
                marker='o',
                label=sb,
                linewidth=2
            )
    ax.set_xlabel('work_mem (MB)', fontsize=11)
    ax.set_ylabel('Throughput (txn/s)', fontsize=11)
    ax.set_title('Throughput médio por work_mem — linhas por shared_buffers', fontsize=12, fontweight='bold')
    ax.legend(title='shared_buffers', fontsize=9)
    ax.grid(True, alpha=0.3)
    
    # 1.2) Throughput vs shared_buffers
    ax = axes[0, 1]
    for wm, sub in result_sorted.groupby('work_mem_mb'):
        sub = sub.sort_values('sb_mb')
        if 'throughput_txn_s_mean' in sub.columns:
            label = f"{int(wm)} MB" if pd.notna(wm) else str(wm)
            ax.plot(
                sub['sb_mb'],
                sub['throughput_txn_s_mean'],
                marker='o',
                label=label,
                linewidth=2
            )
    ax.set_xlabel('shared_buffers (MB)', fontsize=11)
    ax.set_ylabel('Throughput (txn/s)', fontsize=11)
    ax.set_title('Throughput médio por shared_buffers — linhas por work_mem', fontsize=12, fontweight='bold')
    ax.legend(title='work_mem', fontsize=9)
    ax.grid(True, alpha=0.3)
    
    # 2.1) Response time vs work_mem
    ax = axes[1, 0]
    for sb, sub in result_sorted.groupby('shared_buffers'):
        sub = sub.sort_values('work_mem_mb')
        if 'response_time_ms_mean' in sub.columns:
            ax.plot(
                sub['work_mem_mb'],
                sub['response_time_ms_mean'],
                marker='o',
                label=sb,
                linewidth=2
            )
    ax.set_xlabel('work_mem (MB)', fontsize=11)
    ax.set_ylabel('Response Time (ms)', fontsize=11)
    ax.set_title('Response time médio por work_mem — linhas por shared_buffers', fontsize=12, fontweight='bold')
    ax.legend(title='shared_buffers', fontsize=9)
    ax.grid(True, alpha=0.3)
    
    # 2.2) Response time vs shared_buffers
    ax = axes[1, 1]
    for wm, sub in result_sorted.groupby('work_mem_mb'):
        sub = sub.sort_values('sb_mb')
        if 'response_time_ms_mean' in sub.columns:
            label = f"{int(wm)} MB" if pd.notna(wm) else str(wm)
            ax.plot(
                sub['sb_mb'],
                sub['response_time_ms_mean'],
                marker='o',
                label=label,
                linewidth=2
            )
    ax.set_xlabel('shared_buffers (MB)', fontsize=11)
    ax.set_ylabel('Response Time (ms)', fontsize=11)
    ax.set_title('Response time médio por shared_buffers — linhas por work_mem', fontsize=12, fontweight='bold')
    ax.legend(title='work_mem', fontsize=9)
    ax.grid(True, alpha=0.3)
    
    plot_path = plots_dir / f"{input_path.stem}_summary.png"
    fig.savefig(plot_path, dpi=150, bbox_inches='tight')
    plt.close(fig)
    
    # Plot 2: Abort rate (se existir)
    if 'abort_rate_percent_mean' in result_sorted.columns and result_sorted['abort_rate_percent_mean'].notna().any():
        fig, axes = plt.subplots(nrows=1, ncols=2, figsize=(16, 6), constrained_layout=True)
        
        # Abort rate vs work_mem
        ax = axes[0]
        for sb, sub in result_sorted.groupby('shared_buffers'):
            sub = sub.sort_values('work_mem_mb')
            ax.plot(
                sub['work_mem_mb'],
                sub['abort_rate_percent_mean'],
                marker='o',
                label=sb,
                linewidth=2
            )
        ax.set_xlabel('work_mem (MB)', fontsize=11)
        ax.set_ylabel('Abort Rate (%)', fontsize=11)
        ax.set_title('Abort rate médio por work_mem — linhas por shared_buffers', fontsize=12, fontweight='bold')
        ax.legend(title='shared_buffers', fontsize=9)
        ax.grid(True, alpha=0.3)
        
        # Abort rate vs shared_buffers
        ax = axes[1]
        for wm, sub in result_sorted.groupby('work_mem_mb'):
            sub = sub.sort_values('sb_mb')
            label = f"{int(wm)} MB" if pd.notna(wm) else str(wm)
            ax.plot(
                sub['sb_mb'],
                sub['abort_rate_percent_mean'],
                marker='o',
                label=label,
                linewidth=2
            )
        ax.set_xlabel('shared_buffers (MB)', fontsize=11)
        ax.set_ylabel('Abort Rate (%)', fontsize=11)
        ax.set_title('Abort rate médio por shared_buffers — linhas por work_mem', fontsize=12, fontweight='bold')
        ax.legend(title='work_mem', fontsize=9)
        ax.grid(True, alpha=0.3)
        
        abort_plot_path = plots_dir / f"{input_path.stem}_abort_rate.png"
        fig.savefig(abort_plot_path, dpi=150, bbox_inches='tight')
        plt.close(fig)
        print(f"Plot de abort rate guardado em: {abort_plot_path}")
    # Plot 3: Transaction types (se existir)
    transaction_mean_cols = [col for col in result.columns if col.endswith('_ms_mean') and col.startswith(('Create', 'Star', 'Close', 'Get', 'Search'))]
    
    if transaction_mean_cols:
        # Criar um plot para cada tipo de transação
        num_transactions = len(transaction_mean_cols)
        if num_transactions > 0:
            rows = (num_transactions + 1) // 2
            fig, axes = plt.subplots(nrows=rows, ncols=2, figsize=(16, 6*rows), constrained_layout=True)
            axes = axes.flatten() if num_transactions > 1 else [axes]
            
            for idx, col in enumerate(transaction_mean_cols):
                ax = axes[idx]
                transaction_type = col.replace('_ms_mean', '')
                
                for sb, sub in result_sorted.groupby('shared_buffers'):
                    sub = sub.sort_values('work_mem_mb')
                    if sub[col].notna().any():
                        ax.plot(
                            sub['work_mem_mb'],
                            sub[col],
                            marker='o',
                            label=sb,
                            linewidth=2
                        )
                
                ax.set_xlabel('work_mem (MB)', fontsize=10)
                ax.set_ylabel('Response Time (ms)', fontsize=10)
                ax.set_title(f'{transaction_type} — tempo médio por work_mem', fontsize=11, fontweight='bold')
                ax.legend(title='shared_buffers', fontsize=8)
                ax.grid(True, alpha=0.3)
            
            # Esconder axes extras se houver número ímpar de transações
            for idx in range(num_transactions, len(axes)):
                axes[idx].axis('off')
            
            trans_plot_path = plots_dir / f"{input_path.stem}_transactions.png"
            fig.savefig(trans_plot_path, dpi=150, bbox_inches='tight')
            plt.close(fig)
            print(f"Plot de tipos de transação guardado em: {trans_plot_path}")
    
def analyze_transactional_results(input_csv: str, output_csv: str = None):
    """
    Analisa resultados do benchmark transacional e gera estatísticas agregadas.
    
    Args:
        input_csv: Caminho para o CSV com os resultados brutos
        output_csv: Caminho para o CSV de saída (opcional)
    """
    
    # Criar ficheiro de relatório
    input_path = Path(input_csv)
    report_path = input_path.parent / f"{input_path.stem}_report.txt"
    
    # Ler CSV
    try:
        df = pd.read_csv(input_csv)
    except FileNotFoundError:
        print(f"Erro: Ficheiro não encontrado: {input_csv}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Erro ao ler CSV: {e}", file=sys.stderr)
        sys.exit(1)
    
    # Validar colunas essenciais
    required_cols = ['shared_buffers', 'work_mem_mb', 'throughput_txn_s', 'response_time_ms']
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        print(f"Erro: Colunas obrigatórias em falta: {missing_cols}", file=sys.stderr)
        sys.exit(1)
    
    # Converter colunas numéricas (pode ter strings vazias)
    numeric_cols = [
        'throughput_txn_s', 'response_time_ms', 'abort_rate_percent',
        'CreateRepository_ms', 'StarRepository_ms', 'CreateCommit_ms',
        'CreateTicket_ms', 'CloseTicket_ms', 'GetRepositoryInfo_ms',
        'GetRepositoriesByLanguage_ms', 'GetUserInfo_ms', 'GetTicketInfo_ms',
        'SearchRepositories_ms'
    ]
    
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    
    # Remover linhas onde throughput é NaN (falhas de execução)
    df_valid = df.dropna(subset=['throughput_txn_s'])
    
    if len(df_valid) == 0:
        print("Erro: Nenhum resultado válido encontrado no CSV.", file=sys.stderr)
        sys.exit(1)
    
    # Abrir ficheiro de relatório
    report = open(report_path, 'w', encoding='utf-8')
    
    report.write(f"Ficheiro lido: {input_csv}\n")
    report.write(f"Total de runs: {len(df)}\n")
    report.write(f"Runs válidos: {len(df_valid)}\n")
    report.write(f"Runs falhados: {len(df) - len(df_valid)}\n")
    report.write("\n")
    
    # Agrupar por shared_buffers e work_mem_mb
    groupby_cols = ['shared_buffers', 'work_mem_mb']
    
    # Definir funções de agregação
    agg_funcs = {
        'throughput_txn_s': ['mean', 'median', 'std', 'min', 'max'],
        'response_time_ms': ['mean', 'median', 'std', 'min', 'max'],
        'abort_rate_percent': ['mean', 'median', 'std', 'min', 'max'],
    }
    
    # Adicionar funções para métricas por tipo de transação (se existirem)
    transaction_metrics = [
        'CreateRepository_ms', 'StarRepository_ms', 'CreateCommit_ms',
        'CreateTicket_ms', 'CloseTicket_ms', 'GetRepositoryInfo_ms',
        'GetRepositoriesByLanguage_ms', 'GetUserInfo_ms', 'GetTicketInfo_ms',
        'SearchRepositories_ms'
    ]
    
    for metric in transaction_metrics:
        if metric in df_valid.columns and df_valid[metric].notna().any():
            agg_funcs[metric] = ['mean', 'median', 'std']
    
    # Agregar
    result = df_valid.groupby(groupby_cols, as_index=False).agg(agg_funcs)
    
    # Flatten multi-level columns
    result.columns = ['_'.join(col).strip('_') if col[1] else col[0] for col in result.columns.values]
    
    # Adicionar contagem de runs
    run_counts = df_valid.groupby(groupby_cols).size().reset_index(name='num_runs')
    result = result.merge(run_counts, on=groupby_cols, how='left')
    
    # Reordenar colunas para melhor legibilidade
    priority_cols = [
        'shared_buffers', 'work_mem_mb', 'num_runs',
        'throughput_txn_s_mean', 'throughput_txn_s_median', 'throughput_txn_s_std',
        'response_time_ms_mean', 'response_time_ms_median', 'response_time_ms_std',
        'abort_rate_percent_mean', 'abort_rate_percent_median', 'abort_rate_percent_std'
    ]
    
    other_cols = [col for col in result.columns if col not in priority_cols]
    final_cols = [col for col in priority_cols if col in result.columns] + other_cols
    result = result[final_cols]
    
    # Arredondar valores numéricos
    numeric_result_cols = result.select_dtypes(include=['float64', 'int64']).columns
    report.write("=" * 80 + "\n")
    report.write("RESUMO DAS MÉTRICAS PRINCIPAIS (agrupado por shared_buffers e work_mem)\n")
    report.write("=" * 80 + "\n")
    report.write("\n")
    
    # Exibir apenas as colunas principais
    display_cols = [
        'shared_buffers', 'work_mem_mb', 'num_runs',
        'throughput_txn_s_mean', 'response_time_ms_mean', 'abort_rate_percent_mean'
    ]
    display_cols = [col for col in display_cols if col in result.columns]
    
    report.write(result[display_cols].to_string(index=False) + "\n")
    report.write("\n")
    
    print(result[display_cols].to_string(index=False))
    print()
    
    # Encontrar melhor configuração (maior throughput)
    if 'throughput_txn_s_mean' in result.columns:
        best_idx = result['throughput_txn_s_mean'].idxmax()
        best_config = result.loc[best_idx]
        
        report.write("=" * 80 + "\n")
        report.write("MELHOR CONFIGURAÇÃO (maior throughput médio)\n")
        report.write("=" * 80 + "\n")
        report.write(f"shared_buffers: {best_config['shared_buffers']}\n")
        report.write(f"work_mem: {best_config['work_mem_mb']} MB\n")
        report.write(f"Throughput: {best_config['throughput_txn_s_mean']:.3f} txn/s\n")
        report.write(f"Response Time: {best_config['response_time_ms_mean']:.3f} ms\n")
        if 'abort_rate_percent_mean' in best_config:
            report.write(f"Abort Rate: {best_config['abort_rate_percent_mean']:.3f}%\n")
        report.write("\n")
    
    # Encontrar pior configuração (menor throughput)
    if 'throughput_txn_s_mean' in result.columns:
        worst_idx = result['throughput_txn_s_mean'].idxmin()
        worst_config = result.loc[worst_idx]
        
        report.write("=" * 80 + "\n")
        report.write("PIOR CONFIGURAÇÃO (menor throughput médio)\n")
        report.write("=" * 80 + "\n")
        report.write(f"shared_buffers: {worst_config['shared_buffers']}\n")
        report.write(f"work_mem: {worst_config['work_mem_mb']} MB\n")
        report.write(f"Throughput: {worst_config['throughput_txn_s_mean']:.3f} txn/s\n")
        report.write(f"Response Time: {worst_config['response_time_ms_mean']:.3f} ms\n")
        if 'abort_rate_percent_mean' in worst_config:
            report.write(f"Abort Rate: {worst_config['abort_rate_percent_mean']:.3f}%\n")
        report.write("\n")
    
    # Guardar CSV de saída
    if output_csv:
        try:
            result.to_csv(output_csv, index=False)
            csv_output_path = output_csv
        except Exception as e:
            print(f"Erro ao guardar CSV: {e}", file=sys.stderr)
            sys.exit(1)
    else:
        # Se não especificado, guardar no mesmo diretório com sufixo _analysis
        output_path = input_path.parent / f"{input_path.stem}_analysis.csv"
        try:
            result.to_csv(output_path, index=False)
            csv_output_path = output_path
        except Exception as e:
            print(f"Erro ao guardar CSV: {e}", file=sys.stderr)
            sys.exit(1)
    
    # Exibir análise por tipo de transação (se disponível)
    transaction_mean_cols = [col for col in result.columns if col.endswith('_ms_mean') and col.startswith(('Create', 'Star', 'Close', 'Get', 'Search'))]
    
    if transaction_mean_cols:
        print()
        report.write("\n")
        report.write("=" * 80 + "\n")
        report.write("ANÁLISE POR TIPO DE TRANSAÇÃO (tempo médio em ms)\n")
        report.write("=" * 80 + "\n")
        report.write("\n")
        
        # Para cada configuração, mostrar os tempos por transação
        for _, row in result.iterrows():
            report.write(f"Config: sb={row['shared_buffers']}, wm={row['work_mem_mb']}MB\n")
            for col in transaction_mean_cols:
                if pd.notna(row[col]):
                    transaction_type = col.replace('_ms_mean', '')
                    report.write(f"  {transaction_type}: {row[col]:.3f} ms\n")
            report.write("\n")
    
    # Fechar ficheiro de relatório
    report.close()
    
    # Gerar plots
    generate_plots(result, input_csv)
    
    # Imprimir apenas os caminhos dos ficheiros gerados
    print(f"Análise concluída!")
    print(f"  Relatório: {report_path}")
    print(f"  CSV: {csv_output_path}")
    print(f"  Plots: {input_path.parent / 'plots' / input_path.stem}/")

def main():
    parser = argparse.ArgumentParser(
        description="Análise de resultados de benchmark transacional",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos:
  python3 analyze_transactional.py results/transactional_sb_wm_matrix.csv
  python3 analyze_transactional.py results/transactional_sb_wm_matrix.csv --output results/analysis.csv
        """
    )
    
    parser.add_argument(
        'input_csv',
        help='Ficheiro CSV com resultados do benchmark'
    )
    
    parser.add_argument(
        '-o', '--output',
        dest='output_csv',
        help='Ficheiro CSV de saída para a análise (opcional)'
    )
    
    args = parser.parse_args()
    
    analyze_transactional_results(args.input_csv, args.output_csv)


if __name__ == '__main__':
    main()
