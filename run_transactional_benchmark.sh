#!/usr/bin/env bash
set -euo pipefail

# ============================================================================
# run_transactional_benchmark.sh - Benchmark Transacional com Variação de Parâmetros
# ============================================================================
# Este script executa o benchmark transacional (Java) variando shared_buffers
# e work_mem, realizando múltiplas runs e exportando métricas para CSV.
#
# Uso: ./run_transactional_benchmark.sh 
# ============================================================================

# --- Configuração de trace e sudo ---
if [[ "${TRACE:-0}" -eq 1 ]]; then
  set -x
fi

echo "Autenticar sudo (será pedida a password apenas uma vez)..."
if ! sudo -v; then
  echo "Erro: autenticação sudo falhou." >&2
  exit 1
fi
( while true; do sudo -n true 2>/dev/null || break; sleep 60; done ) &
_sudo_keepalive_pid=$!
trap 'kill $_sudo_keepalive_pid 2>/dev/null || true' EXIT

# Validar PGPASSWORD ou ~/.pgpass
if [[ -z "${PGPASSWORD:-}" ]] && [[ ! -f "${HOME}/.pgpass" ]]; then
  echo "Aviso: PGPASSWORD não definido e ~/.pgpass não existe." >&2
  echo "Define PGPASSWORD ou cria ~/.pgpass para execução sem prompts." >&2
fi

# ============================================================================
# Configuração - Editar conforme necessário
# ============================================================================

# Conexão PostgreSQL
PGHOST="${PGHOST:-localhost}"
PGPORT="${PGPORT:-5432}"
PGUSER="${PGUSER:-postgres}"
PGDB="${PGDB:-postgres}"

# Diretório de saída
OUT_DIR="${1:-results}"
OUT_CSV="${OUT_DIR}/transactional_unaltered_sb_wm_matrix.csv"

# Parâmetros do benchmark (editar conforme necessário)
WARMUP="${WARMUP:-15}"      # segundos de warmup
RUNTIME="${RUNTIME:-180}"   # segundos de execução
CLIENTS="${CLIENTS:-16}"    # número de clientes/threads

# Valores a testar (editar conforme necessário)
SB_VALUES=("128MB"  "512MB"  "1GB")
WM_VALUES=( 4 16 32)
RUNS=(1 )

# Path do JAR do benchmark
JAR_PATH="transactional/target/transactional-1.0-SNAPSHOT.jar"

# ============================================================================
# Validações
# ============================================================================

# Verificar dependências
command -v psql >/dev/null || { echo "psql não encontrado"; exit 1; }
command -v java >/dev/null || { echo "java não encontrado"; exit 1; }

# Verificar se JAR existe, se não existir compilar
if [[ ! -f "$JAR_PATH" ]]; then
  echo "JAR não encontrado em ${JAR_PATH}"
  echo "Compilando projeto com Maven..."
  
  # Verificar se Maven está disponível
  if ! command -v mvn >/dev/null; then
    echo "Erro: Maven não encontrado. Instale Maven ou compile manualmente." >&2
    exit 1
  fi
  
  # Compilar projeto
  cd transactional
  if ! mvn clean package -DskipTests; then
    echo "Erro: Falha ao compilar projeto." >&2
    exit 1
  fi
  cd ..
  
  # Verificar novamente se JAR foi criado
  if [[ ! -f "$JAR_PATH" ]]; then
    echo "Erro: JAR não foi criado após compilação." >&2
    exit 1
  fi
  
  echo "Compilação concluída com sucesso!"
fi

# Criar diretório de saída
mkdir -p "$OUT_DIR"

# ============================================================================
# Guardar configuração original
# ============================================================================

echo "=== Guardando configuração original do PostgreSQL ==="
orig_sb=$(PGPASSWORD="${PGPASSWORD:-}" psql -q -t -A -h "$PGHOST" -U "$PGUSER" -d "$PGDB" -c "SHOW shared_buffers;")
orig_wm=$(PGPASSWORD="${PGPASSWORD:-}" psql -q -t -A -h "$PGHOST" -U "$PGUSER" -d "$PGDB" -c "SHOW work_mem;")
echo "Original shared_buffers = ${orig_sb}"
echo "Original work_mem = ${orig_wm}"

# ============================================================================
# Criar cabeçalho do CSV
# ============================================================================

echo "shared_buffers,work_mem_mb,run,warmup_s,runtime_s,clients,throughput_txn_s,response_time_ms,abort_rate_percent,CreateRepository_ms,StarRepository_ms,CreateCommit_ms,CreateTicket_ms,CloseTicket_ms,GetRepositoryInfo_ms,GetRepositoriesByLanguage_ms,GetUserInfo_ms,GetTicketInfo_ms,SearchRepositories_ms" > "$OUT_CSV"

# ============================================================================
# Loop principal: testar todas as combinações
# ============================================================================

total_tests=$((${#SB_VALUES[@]} * ${#WM_VALUES[@]} * ${#RUNS[@]}))
current_test=0

sudo -u postgres psql -c "ALTER SYSTEM SET random_page_cost=1.1;"

for sb in "${SB_VALUES[@]}"; do
  echo ""
  echo "========================================================================"
  echo "Aplicando shared_buffers = ${sb}"
  echo "========================================================================"
  
  # Alterar shared_buffers (requer restart)
  sudo -u postgres psql -c "ALTER SYSTEM SET shared_buffers = '${sb}';"
  sudo systemctl restart postgresql
  sleep 3
  
  # Confirmar aplicação
  current_sb=$(PGPASSWORD="${PGPASSWORD:-}" psql -q -t -A -h "$PGHOST" -U "$PGUSER" -d "$PGDB" -c "SHOW shared_buffers;")
  echo "shared_buffers confirmado = ${current_sb}"
  
  for wm in "${WM_VALUES[@]}"; do
    echo ""
    echo "--------------------------------------------------------------------"
    echo "Testando work_mem = ${wm}MB com shared_buffers = ${sb}"
    echo "--------------------------------------------------------------------"
    
    # Definir work_mem na sessão (não requer restart)
    PGPASSWORD="${PGPASSWORD:-}" psql -q -h "$PGHOST" -U "$PGUSER" -d "$PGDB" -c "ALTER DATABASE ${PGDB} SET work_mem = '${wm}MB';"
    
    # Confirmar work_mem (nova conexão)
    current_wm=$(PGPASSWORD="${PGPASSWORD:-}" psql -q -t -A -h "$PGHOST" -U "$PGUSER" -d "$PGDB" -c "SHOW work_mem;")
    echo "work_mem confirmado = ${current_wm}"
    
    for run in "${RUNS[@]}"; do
      current_test=$((current_test + 1))
      echo ""
      echo ">>> Run ${run}/1 (Teste ${current_test}/${total_tests}) - sb=${sb} wm=${wm}MB <<<"
      
      # Construir JDBC URL
      jdbc_url="jdbc:postgresql://${PGHOST}:${PGPORT}/${PGDB}"
      
      # Executar benchmark e capturar output
      tmp_output=$(mktemp)
      
      # Executar JAR e capturar saída
      if ! java -jar "$JAR_PATH" \
        -d "$jdbc_url" \
        -U "$PGUSER" \
        -P "${PGPASSWORD:-postgres}" \
        -W "$WARMUP" \
        -R "$RUNTIME" \
        -c "$CLIENTS" > "$tmp_output" 2>&1; then
        echo "Erro ao executar benchmark (sb=${sb} wm=${wm} run=${run})" >&2
        cat "$tmp_output" >&2
        rm -f "$tmp_output"
        continue
      fi
      
      # Exibir output completo
      cat "$tmp_output"
      
      # Extrair métricas do output
      throughput=$(grep "throughput (txn/s)" "$tmp_output" | awk -F' = ' '{print $2}' || echo "")
      response_time=$(grep "response time (ms)" "$tmp_output" | awk -F' = ' '{print $2}' || echo "")
      abort_rate=$(grep "abort rate (%)" "$tmp_output" | awk -F' = ' '{print $2}' || echo "")
      
      # Extrair métricas por tipo de transação
      create_repo=$(grep "^CreateRepository = " "$tmp_output" | awk -F' = ' '{print $2}' || echo "")
      star_repo=$(grep "^StarRepository = " "$tmp_output" | awk -F' = ' '{print $2}' || echo "")
      create_commit=$(grep "^CreateCommit = " "$tmp_output" | awk -F' = ' '{print $2}' || echo "")
      create_ticket=$(grep "^CreateTicket = " "$tmp_output" | awk -F' = ' '{print $2}' || echo "")
      close_ticket=$(grep "^CloseTicket = " "$tmp_output" | awk -F' = ' '{print $2}' || echo "")
      get_repo_info=$(grep "^GetRepositoryInfo = " "$tmp_output" | awk -F' = ' '{print $2}' || echo "")
      get_repos_by_lang=$(grep "^GetRepositoriesByLanguage = " "$tmp_output" | awk -F' = ' '{print $2}' || echo "")
      get_user_info=$(grep "^GetUserInfo = " "$tmp_output" | awk -F' = ' '{print $2}' || echo "")
      get_ticket_info=$(grep "^GetTicketInfo = " "$tmp_output" | awk -F' = ' '{print $2}' || echo "")
      search_repos=$(grep "^SearchRepositories = " "$tmp_output" | awk -F' = ' '{print $2}' || echo "")
      
      rm -f "$tmp_output"
      
      # Validar se extraímos as métricas principais
      if [[ -z "$throughput" ]] || [[ -z "$response_time" ]]; then
        echo "Aviso: Métricas não extraídas corretamente (sb=${sb} wm=${wm} run=${run})" >&2
        throughput=""
        response_time=""
        abort_rate=""
      fi
      
      # Escrever linha no CSV
      echo "${sb},${wm},${run},${WARMUP},${RUNTIME},${CLIENTS},${throughput},${response_time},${abort_rate},${create_repo},${star_repo},${create_commit},${create_ticket},${close_ticket},${get_repo_info},${get_repos_by_lang},${get_user_info},${get_ticket_info},${search_repos}" >> "$OUT_CSV"
      
      echo "Métricas: throughput=${throughput} txn/s, response_time=${response_time} ms, abort_rate=${abort_rate}%"
      
      # Pausa entre runs
      sleep 2
    done
    
    # Resetar work_mem após cada combinação wm
    PGPASSWORD="${PGPASSWORD:-}" psql -q -h "$PGHOST" -U "$PGUSER" -d "$PGDB" -c "ALTER DATABASE ${PGDB} RESET work_mem;"
  done
done

# ============================================================================
# Restaurar configuração original
# ============================================================================

echo ""
echo "========================================================================"
echo "Restaurando configuração original do PostgreSQL"
echo "========================================================================"

sudo -u postgres psql -c "ALTER SYSTEM SET shared_buffers = '${orig_sb}';"
PGPASSWORD="${PGPASSWORD:-}" psql -q -h "$PGHOST" -U "$PGUSER" -d "$PGDB" -c "ALTER DATABASE ${PGDB} RESET work_mem;"
sudo systemctl restart postgresql

echo "Configuração restaurada e PostgreSQL reiniciado."
echo ""
echo "========================================================================"
echo "Benchmark concluído!"
echo "========================================================================"
echo "Resultados guardados em: ${OUT_CSV}"
echo "Total de testes executados: ${current_test}"
echo ""
echo "Para analisar os resultados, execute:"
echo "  python3 analyze_transactional.py ${OUT_CSV}"
