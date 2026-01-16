#!/usr/bin/env bash
set -euo pipefail

# --- inicio: ensure sudo timestamp + PGPASSWORD check ---
# activa trace se necessário: TRACE=1 ./testes.sh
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

# exigir credenciais psql via PGPASSWORD ou ~/.pgpass
if [[ -z "${PGPASSWORD:-}" ]] && [[ ! -f "${HOME}/.pgpass" ]]; then
  echo "Aviso: PGPASSWORD não definido e ~/.pgpass não existe. psql pode pedir password durante a execução." >&2
  echo "Define PGPASSWORD ou cria ~/.pgpass para execução sem prompts." >&2
  # opcional: exit 1
fi
# --- fim ---

# Configuráveis (ou exportar antes de executar)
PGHOST="${PGHOST:-localhost}"
PGUSER="${PGUSER:-postgres}"
PGDB="${PGDB:-postgres}"
QUERY_FILE="${1:-analytical/Q1.sql}"
OUT_DIR="${2:-results}"
OUT_CSV="${OUT_DIR}/query_sb_wm_matrix.csv"

# Valores a testar (editar conforme necessário)
SB_VALUES=("128MB" "256MB" "512MB" "1GB" "2GB")
WM_VALUES=(2 4 8 16)
RUNS=(1 2 3 4 5)

command -v jq >/dev/null || { echo "Instala 'jq' (sudo apt install jq)"; exit 1; }
command -v psql >/dev/null || { echo "psql não encontrado"; exit 1; }

# Verifica privilégio para reiniciar (avisar se não houver)
if ! sudo -n true 2>/dev/null; then
  echo "AVISO: Pode pedir password sudo para reiniciar PostgreSQL."
fi

mkdir -p "$OUT_DIR"
echo "sb_value,work_mem_mb,run,shown_work_mem,shown_shared_buffers,planning_time_ms,execution_time_ms" > "$OUT_CSV"

# guarda valor original para restaurar no fim
orig_sb=$(PGPASSWORD="${PGPASSWORD:-}" psql -q -t -A -h "$PGHOST" -U "$PGUSER" -d "$PGDB" -c "SHOW shared_buffers;")
echo "Original shared_buffers=${orig_sb}"

for sb in "${SB_VALUES[@]}"; do
  echo "== Applying shared_buffers=${sb} =="
  sudo -u postgres psql -c "ALTER SYSTEM SET shared_buffers = '${sb}';"
  sudo systemctl restart postgresql
  sleep 2

  # confirma aplicação
  current_sb=$(PGPASSWORD="${PGPASSWORD:-}" psql -q -t -A -h "$PGHOST" -U "$PGUSER" -d "$PGDB" -c "SHOW shared_buffers;")
  echo "shared_buffers now = ${current_sb}"

  for wm in "${WM_VALUES[@]}"; do
    for run in "${RUNS[@]}"; do
      # obtém SHOW work_mem e SHOW shared_buffers numa chamada separada
      tmp_show=$(mktemp)
      printf "SET work_mem='${wm}MB';\nSHOW work_mem;\nSHOW shared_buffers;\n" > "$tmp_show"
      show_out=$(PGPASSWORD="${PGPASSWORD:-}" psql -q -t -A -h "$PGHOST" -U "$PGUSER" -d "$PGDB" -f "$tmp_show")
      rm -f "$tmp_show"

      shown_work_mem=$(printf "%s\n" "$show_out" | sed -n '1p' || true)
      shown_shared_buffers=$(printf "%s\n" "$show_out" | sed -n '2p' || true)

      # obtém EXPLAIN (ANALYZE, FORMAT JSON) numa chamada separada e guarda o JSON
      tmp_explain=$(mktemp)
      printf "SET work_mem='${wm}MB';\nEXPLAIN (ANALYZE, FORMAT JSON)\n" > "$tmp_explain"
      cat "$QUERY_FILE" >> "$tmp_explain"
      explain_json=$(PGPASSWORD="${PGPASSWORD:-}" psql -q -t -A -h "$PGHOST" -U "$PGUSER" -d "$PGDB" -f "$tmp_explain")
      rm -f "$tmp_explain"

      if [[ -z "${explain_json//[[:space:]]/}" ]]; then
        echo "Aviso: EXPLAIN JSON vazio para sb=${sb} wm=${wm} run=${run}" >&2
        planning_exec="\"\",\"\""
      else
        planning_exec=$(printf "%s\n" "$explain_json" | jq -r '.[0] | [.["Planning Time"], .["Execution Time"]] | @csv' 2>/dev/null || echo "\"\",\"\"")
      fi

      # escreve CSV (ex.: 128MB,2,1,2MB,128MB,"13.869","23659.21")
      echo "${sb},${wm},${run},${shown_work_mem},${shown_shared_buffers},${planning_exec}" >> "$OUT_CSV"
      echo "sb=${sb} wm=${wm} run=${run} -> shown_work_mem=${shown_work_mem} shown_shared_buffers=${shown_shared_buffers} planning/execution=${planning_exec}"
    done
  done
done

# restaurar original
echo "Restoring shared_buffers to ${orig_sb}"
sudo -u postgres psql -c "ALTER SYSTEM SET shared_buffers = '${orig_sb}';"
sudo systemctl restart postgresql
echo "Restored and restarted PostgreSQL."

echo "Results: ${OUT_CSV}"
