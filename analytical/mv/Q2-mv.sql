CREATE MATERIALIZED VIEW IF NOT EXISTS mv_repository_languages AS
SELECT 
    rl.repository_id,
    (array_agg(l.name ORDER BY rl.size DESC))[:3] AS languages
FROM repository_languages rl
JOIN language l ON l.id = rl.language_id
GROUP BY rl.repository_id;