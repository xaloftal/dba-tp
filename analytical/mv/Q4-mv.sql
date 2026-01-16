CREATE MATERIALIZED VIEW cache_recs_christopherharmon25 AS
  SELECT
      r.id,
      r.owner || '/' || r.name,
      r.description
  FROM (
      SELECT s3.repository_id
      FROM star s1
      JOIN star s2 ON s1.repository_id = s2.repository_id
          AND s2.username <> 'christopherharmon25'
      JOIN star s3 ON s3.username = s2.username
      LEFT JOIN star s_check ON s3.repository_id = s_check.repository_id
          AND s_check.username = 'christopherharmon25'
      WHERE s1.username = 'christopherharmon25'
        AND s_check.repository_id IS NULL
      GROUP BY s3.repository_id
      ORDER BY count(*) DESC
      LIMIT 25
  ) AS top_ids
  JOIN repository r ON r.id = top_ids.repository_id
  ORDER BY r.id;