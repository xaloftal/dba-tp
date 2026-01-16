CREATE MATERIALIZED VIEW tickets_perf_mv AS
SELECT ticket_id, repository_id, created_by, type,
       title, data, closed_at, opened_at,
       (closed_at - opened_at) AS time_to_close
FROM ticket
WHERE status <> 'open'
  AND length(data) > 300
  AND (title || data) LIKE '%perf%';


CREATE MATERIALIZED VIEW top100_by_type_mv AS
SELECT repository_id, ticket_id, created_by, type, title, time_to_close
FROM (
  SELECT repository_id, ticket_id, created_by, type, title, time_to_close,
         rank() OVER (PARTITION BY type ORDER BY time_to_close DESC) AS rk
  FROM tickets_perf_mv
) x
WHERE rk <= 100;