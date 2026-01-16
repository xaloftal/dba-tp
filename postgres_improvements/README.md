# Melhorias PostgreSQL - Benchmark Transacional

Esta pasta contém scripts SQL para otimizar a base de dados PostgreSQL e melhorar a eficiência e rapidez de resposta do benchmark transacional.

## Ordem de Aplicação

Execute os scripts pela seguinte ordem:

1. **01_indexes.sql** - Índices para joins, filtros e ordenações
2. **02_ticket_id_sequence.sql** - Resolver contenção na geração de ticket_id
3. **03_full_text_search.sql** - Otimizar pesquisas full-text

## Como Aplicar

### Aplicar todos os scripts de uma vez:
```bash
psql -U postgres -d postgres -f postgres_improvements/01_indexes.sql
psql -U postgres -d postgres -f postgres_improvements/02_ticket_id_sequence.sql
psql -U postgres -d postgres -f postgres_improvements/03_full_text_search.sql
```

### Ou aplicar individualmente conforme necessário:
```bash
psql -U postgres -d postgres -f postgres_improvements/01_indexes.sql
```

## Impacto Esperado

- **01_indexes.sql**: Redução de 50-90% na latência de queries com joins e ordenações
- **02_ticket_id_sequence.sql**: Elimina contenção crítica na criação de tickets (reduz abortos)
- **03_full_text_search.sql**: Redução de >90% na latência de pesquisas full-text

## Validação

Após aplicar, validar com:
```sql
-- Ver índices criados
\di

-- Analisar plano de query crítica
EXPLAIN ANALYZE SELECT ... ;

-- Verificar estatísticas
SELECT schemaname, tablename, n_tup_ins, n_tup_upd, n_tup_del 
FROM pg_stat_user_tables;
```

## Rollback

Cada script inclui comentários com comandos DROP para reverter as alterações, se necessário.
