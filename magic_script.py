import subprocess
import json
import argparse
import os
import csv
import sys
import re
import shlex

# ==============================================================================
# FUNÇÕES AUXILIARES
# ==============================================================================

def run_command(command_args, capture=True, check=True, silent=False):
    """Função genérica para executar comandos de linha de comando."""
    if not silent:
        print(f"▶️  A executar: {' '.join(command_args)}")
    try:
        # Usa shell=True para lidar com comandos complexos que podem ter pipes ou redirecionamentos
        return subprocess.run(' '.join(command_args), capture_output=capture, text=True, check=check, shell=True)
    except FileNotFoundError:
        print(f"❌ Erro: O comando '{command_args[0]}' não foi encontrado. Verifique se está instalado.")
        sys.exit(1)
    except subprocess.CalledProcessError as e:
        print(f"❌ Erro ao executar o comando:\n{e.stderr or e.stdout}")
        if check:
            sys.exit(1)
        return e
    return None

def run_psql_command(db_config, env, query, work_mem='4MB'):
    """Executa um comando psql garantindo um formato de saída consistente."""
    set_commands = []
    if work_mem != '4MB':
        set_commands.append(f"SET work_mem = '{work_mem}';")
    set_commands.append("SET random_page_cost = 1.1;")
    
    # Combina os comandos com a query
    if set_commands:
        query = " ".join(set_commands) + query
    
    psql_args = [
        'psql', '-h', db_config['host'], '-p', db_config['port'],
        '-d', db_config['dbname'], '-U', db_config['user'],
        '--quiet', '--no-align', '--tuples-only', '-c', query
    ]    
    try:
        return subprocess.run(psql_args, capture_output=True, text=True, env=env)
    except FileNotFoundError:
        print("❌ Erro: 'psql' não encontrado."); sys.exit(1)

def get_gcp_metadata(metadata_path):
    """Obtém metadados da instância GCP."""
    url = f"http://metadata.google.internal/computeMetadata/v1/{metadata_path}"
    cmd = ['curl', '-H', "Metadata-Flavor: Google", url]
    result = run_command(cmd, silent=True, check=False)
    return result.stdout.strip() if result and result.returncode == 0 else None

def self_stop_vm():
    """Descobre os detalhes da VM e executa o comando para se auto-desligar."""
    print("\n--- 🛑 Modo de Auto-Desligar Ativado ---")
    try:
        vm_name = get_gcp_metadata("instance/name")
        full_zone = get_gcp_metadata("instance/zone")
        project_id = get_gcp_metadata("project/project-id")
        
        if not all([vm_name, full_zone, project_id]):
            print("❌ Falha ao obter metadados da VM. Não é possível auto-desligar."); return
        
        zone = full_zone.split('/')[-1]
        stop_cmd = ['gcloud', 'compute', 'instances', 'stop', vm_name, '--project', project_id, '--zone', zone]
        run_command(stop_cmd, capture=False, check=False)
        print(f"✅ Pedido para parar a VM '{vm_name}' enviado.")
    except Exception as e:
        print(f"❌ Erro durante o auto-desligar: {e}")

def get_results_from_source(source_string, db_config, env):
    """Obtém uma LISTA de linhas de resultado a partir de uma fonte (ficheiro ou query)."""
    if source_string.startswith("file:"):
        filepath = source_string[5:]
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                return [line.strip() for line in lines if line.strip() and not line.startswith('--- Label:')]
        except FileNotFoundError:
            print(f"❌ Erro: Ficheiro não encontrado: {filepath}"); return None
    elif source_string.startswith("query:"):
        process = run_psql_command(db_config, env, source_string[6:])
        if process.returncode != 0: return None
        return [line.strip() for line in process.stdout.splitlines() if line.strip()]
    return None

def parse_explain_plan(plan_node, execution_run, label, path="", planning_time=None, execution_time=None, timing_only=False):
    """Extrai recursivamente os dados do plano de execução do EXPLAIN."""
    if timing_only:
        # Modo timing: retorna apenas planning_time e execution_time
        return [{
            'execution_run': execution_run,
            'planning_time_ms': planning_time,
            'execution_time_ms': execution_time
        }]
    
    node_type = plan_node.get("Node Type", "N/A")
    current_path = f"{path}/{node_type}" if path else node_type
    node_data = {
        'execution_run': execution_run, 'label': label, 'path': current_path, 'node_type': node_type,
        'relation_name': plan_node.get("Relation Name", ""), 'alias': plan_node.get("Alias", ""),
        'actual_rows': plan_node.get("Actual Rows", 0), 'actual_total_time_ms': plan_node.get("Actual Total Time", 0),
        'actual_loops': plan_node.get("Actual Loops", 0)
    }
    all_nodes_data = [node_data]
    if "Plans" in plan_node:
        for child_plan in plan_node["Plans"]:
            all_nodes_data.extend(parse_explain_plan(child_plan, execution_run, label, path=current_path))
    return all_nodes_data

# ==============================================================================
# HANDLERS DOS MODOS
# ==============================================================================

def handle_analyze_mode(args, db_config, env):
    """Executa o modo de análise de queries (OLAP)."""
    query_content = ""
    if args.query_file:
        query_filename = os.path.join('analytical', args.query_file)
        try:
            with open(query_filename, 'r', encoding='utf-8') as f:
                query_content = f.read()
            print(f"Query lida de '{query_filename}'.")
        except FileNotFoundError:
            print(f"Erro: Ficheiro '{query_filename}' não encontrado.")
            sys.exit(1)
    elif args.query_string:
        query_content = args.query_string
        print("Query recebida do terminal.")

    if args.clear:
        if args.output and os.path.exists(args.output):
            os.remove(args.output)
        if args.results_file and os.path.exists(args.results_file):
            os.remove(args.results_file)

    if args.explain:
        all_results = []
        # Se -tt está ativado, força 3 execuções
        times_to_run = 3 if args.totaltime and args.times == 1 else args.times
        print(f"A executar análise {times_to_run} vez(es) com:")
        print(f"  - work_mem = {args.work_mem}")
        print(f"  - random_page_cost = 1.1")
        for i in range(1, times_to_run + 1):
            process = run_psql_command(db_config, env, f"EXPLAIN (ANALYZE, VERBOSE, FORMAT JSON) {query_content}", work_mem=args.work_mem)
            if process.returncode == 0 and process.stdout.strip():
                try:
                    explain_output = json.loads(process.stdout)[0]
                    plan = explain_output["Plan"]
                    if args.totaltime:
                        # Modo timing: extrai apenas planning_time e execution_time
                        planning_time = explain_output.get("Planning Time")
                        execution_time = explain_output.get("Execution Time")
                        all_results.extend(parse_explain_plan(plan, i, args.label or "", planning_time=planning_time, execution_time=execution_time, timing_only=True))
                    else:
                        # Modo normal: extrai detalhes do plano
                        all_results.extend(parse_explain_plan(plan, i, args.label or ""))
                except (json.JSONDecodeError, IndexError) as e:
                    print(f"  Erro ao analisar JSON na execução {i}: {e}")
        if all_results:
            # Se -tt está ativado, calcula médias e total
            if args.totaltime and len(all_results) > 0:
                planning_times = [r['planning_time_ms'] for r in all_results if r.get('planning_time_ms') is not None]
                execution_times = [r['execution_time_ms'] for r in all_results if r.get('execution_time_ms') is not None]
                
                if planning_times and execution_times:
                    mean_planning = sum(planning_times) / len(planning_times)
                    mean_execution = sum(execution_times) / len(execution_times)
                    total_mean = mean_planning + mean_execution
                    
                    # Adiciona linha com as médias
                    all_results.append({
                        'execution_run': 'MEAN',
                        'planning_time_ms': mean_planning,
                        'execution_time_ms': mean_execution
                    })
                    
                    # Adiciona linha com o total
                    all_results.append({
                        'execution_run': 'TOTAL',
                        'planning_time_ms': '',
                        'execution_time_ms': total_mean
                    })
            
            with open(args.output, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=all_results[0].keys())
                writer.writeheader()
                writer.writerows(all_results)
            print(f"\nAnálise guardada em: {args.output}")

    if args.results_file:
        print("\nA executar query para obter resultados...")
        process = run_psql_command(db_config, env, query_content, work_mem=args.work_mem)
        if process.returncode == 0:
            with open(args.results_file, 'w', encoding='utf-8') as f:
                if args.label: f.write(f"--- Label: {args.label} ---\n\n")
                f.write(process.stdout)
            print(f"Resultados guardados em: {args.results_file}")

def handle_compare_mode(args, db_config, env):
    """Executa o modo de comparação de resultados."""
    print("--- Modo de Comparação ---")
    source1_lines, source2_lines = get_results_from_source(args.source1, db_config, env), get_results_from_source(args.source2, db_config, env)
    if source1_lines is None or source2_lines is None: sys.exit(1)
    
    print("\n--- Resultado da Comparação ---")
    if args.strict_order:
        print("Modo: Ordem Estrita")
        if source1_lines == source2_lines:
            print(f"✅ IGUAIS: Os resultados são idênticos e estão na mesma ordem ({len(source1_lines)} linhas).")
        else:
            print("❌ DIFERENTES: Os resultados não são idênticos na ordem especificada.")
    else:
        print("Modo: Ordem Ignorada")
        if set(source1_lines) == set(source2_lines):
            print(f"✅ IGUAIS: Os resultados contêm as mesmas {len(set(source1_lines))} linhas únicas.")
        else:
            print("❌ DIFERENTES: O conteúdo dos resultados não é o mesmo.")

def handle_benchmark_mode(args, db_config):
    """Executa um benchmark transacional, analisa a sua saída e guarda os resultados de forma estruturada."""
    print("--- 🚀 Modo de Benchmark Transacional (OLTP) ---")
    if args.clear and os.path.exists(args.output):
        os.remove(args.output)
    
    all_results = []
    jdbc_url = f"jdbc:postgresql://{db_config['host']}:{db_config['port']}/{db_config['dbname']}"
    base_command = [
        'java', '-jar', args.jar_path,
        '-d', jdbc_url,
        '-U', db_config['user'],
        '-P', db_config['password'],
        '-W', str(args.warmup),
        '-R', str(args.runtime),
        '-c', str(args.clients)
    ]
    
    print(f"A executar o benchmark {args.times} vez(es)...")
    for i in range(1, args.times + 1):
        print(f"\n--- Execução do Benchmark {i} de {args.times} ---")
        result = run_command(base_command, capture=True, check=False)
        output_text = (result.stdout + "\n" + result.stderr) if result else "Erro fatal na execução do subprocesso."
        
        # Expressões regulares atualizadas para o formato "key = value"
        metrics = {
            'throughput_txn_s': r"throughput \(txn/s\)\s*=\s*([\d\.,]+)",
            'response_time_ms': r"response time \(ms\)\s*=\s*([\d\.,]+)",
            'abort_rate_percent': r"abort rate \(%\)\s*=\s*([\d\.,]+)"
        }
        
        extracted_data = {}
        for key, pattern in metrics.items():
            match = re.search(pattern, output_text)
            if match:
                value_str = match.group(1).replace(',', '.')
                extracted_data[key] = float(value_str)
            else:
                extracted_data[key] = -1.0
        
        if -1.0 in extracted_data.values():
            print("\nAVISO: A saída esperada do benchmark não foi encontrada.")
            print("="*30 + "\nSAÍDA COMPLETA DA APLICAÇÃO JAVA:\n" + output_text.strip() + "\n" + "="*30)

        run_data = {
            'run_number': i,
            'label': args.label or "",
            'warmup_s': args.warmup,
            'runtime_s': args.runtime,
            'clients': args.clients,
            **extracted_data
        }
        all_results.append(run_data)
        
        status_emoji = "✅" if extracted_data.get('throughput_txn_s', -1) > 0 else "❌"
        print(f"{status_emoji} Execução {i} concluída. Throughput: {extracted_data.get('throughput_txn_s', 'N/A')} txn/s.")

    if all_results:
        with open(args.output, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=all_results[0].keys())
            writer.writeheader()
            writer.writerows(all_results)
        print(f"\nResultados do benchmark guardados em: {args.output}")

# ==============================================================================
# FUNÇÃO PRINCIPAL
# ==============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Ferramenta de Análise, Benchmark e Automação para PostgreSQL em GCP.",
        formatter_class=argparse.RawTextHelpFormatter
    )
    
    parser.add_argument('--autostop', action='store_true', help="Para a VM da GCP após a conclusão da tarefa.")
    
    db_group = parser.add_argument_group('Database Configuration')
    db_group.add_argument('--db-name', default='postgres', help="Nome da base de dados (padrão: postgres).")
    db_group.add_argument('--db-user', default='postgres', help="Utilizador da base de dados (padrão: postgres).")
    db_group.add_argument('--db-password', default='postgres', help="Password do utilizador (padrão: postgres).")
    db_group.add_argument('--db-host', default='localhost', help="Host da base de dados (padrão: localhost).")
    db_group.add_argument('--db-port', default='5432', help="Porta da base de dados (padrão: 5432).")

    subparsers = parser.add_subparsers(dest='mode', required=True, help="Modo de operação")

    # --- Parser para o modo 'analyze' ---
    parser_analyze = subparsers.add_parser('analyze', help="Executa uma query analítica (OLAP).")
    query_source_group = parser_analyze.add_mutually_exclusive_group(required=True)
    query_source_group.add_argument('-qf', '--query-file', help="Ficheiro SQL (em 'analytical/').")
    query_source_group.add_argument('-qs', '--query-string', help="String SQL.")
    parser_analyze.add_argument('-o', '--output', help="Ficheiro para análise (CSV). Obrigatório com -e.")
    parser_analyze.add_argument('-rf', '--results-file', help="Ficheiro para o resultado real.")
    parser_analyze.add_argument('-l', '--label', help="Label de identificação para as saídas.")
    parser_analyze.add_argument('-t', '--times', type=int, default=1, help="Número de execuções.")
    parser_analyze.add_argument('-e', '--explain', action='store_true', help="Executar EXPLAIN ANALYZE.")
    parser_analyze.add_argument('-tt', '--totaltime', action='store_true', help="Incluir Planning Time e Execution Time no CSV (requer -e).")
    parser_analyze.add_argument('-wm', '--work-mem', default='4MB', help="Define work_mem para a sessão (padrão: 4MB).")
    parser_analyze.add_argument('-c', '--clear', action='store_true', help="Limpa o ficheiro de saída antes de executar.")

    # --- Parser para o modo 'compare' ---
    parser_compare = subparsers.add_parser('compare', help="Compara os resultados de duas fontes.")
    parser_compare.add_argument('source1', help="Primeira fonte ('file:<path>' ou 'query:<sql>')")
    parser_compare.add_argument('source2', help="Segunda fonte ('file:<path>' ou 'query:<sql>')")
    parser_compare.add_argument('--strict-order', action='store_true', help="Compara considerando a ordem.")

    # --- Parser para o modo 'benchmark' ---
    parser_benchmark = subparsers.add_parser('benchmark', help="Executa um benchmark transacional (OLTP).")
    parser_benchmark.add_argument('--jar-path', default='transactional/target/transactional-1.0-SNAPSHOT.jar', help="Caminho para o ficheiro .jar do benchmark.")
    parser_benchmark.add_argument('-o', '--output', required=True, help="Ficheiro CSV para guardar os resultados.")
    parser_benchmark.add_argument('-l', '--label', help="Label de identificação para o teste.")
    parser_benchmark.add_argument('-t', '--times', type=int, default=1, help="Número de vezes a executar o benchmark.")
    parser_benchmark.add_argument('-W', '--warmup', type=int, default=15, help="Tempo de aquecimento em segundos.")
    parser_benchmark.add_argument('-R', '--runtime', type=int, default=180, help="Tempo de execução do teste em segundos.")
    parser_benchmark.add_argument('-C', '--clients', type=int, default=16, help="Número de clientes/conexões.")
    parser_benchmark.add_argument('-c', '--clear', action='store_true', help="Limpa o ficheiro de saída antes de executar.")

    args = parser.parse_args()

    db_config = {
        "host": args.db_host,
        "port": args.db_port,
        "dbname": args.db_name,
        "user": args.db_user,
        "password": args.db_password
    }

    try:
        if args.mode in ['analyze', 'compare']:
            env = os.environ.copy()
            env['PGPASSWORD'] = db_config['password']
            if args.mode == 'analyze':
                if args.explain and not args.output:
                    parser.error("O argumento -o/--output é obrigatório com -e/--explain.")
                handle_analyze_mode(args, db_config, env)
            else:
                handle_compare_mode(args, db_config, env)
        
        elif args.mode == 'benchmark':
            handle_benchmark_mode(args, db_config)

        print("\nTarefa principal concluída.")
    finally:
        if args.autostop:
            self_stop_vm()

if __name__ == '__main__':
    main()