SELECT repository_id, ticket_id, created_by, type, title, time_to_close
FROM (
    SELECT t.repository_id, t.ticket_id, t.created_by, t.type, t.title, 
           (t.closed_at - t.opened_at) as time_to_close,
        rank() OVER(PARTITION BY type ORDER BY (t.closed_at - t.opened_at) desc) AS rank
    FROM ticket t, users u, repository r
    WHERE 
        status <> 'open'
        and u.username = created_by
        AND (title LIKE '%perf%' OR data LIKE '%perf%')
        AND length(data) > 300 
        AND r.id = repository_id
        AND r.owner <> u.username
        AND NOT r.is_archived
        
)
WHERE rank <= 100
ORDER BY 4, 6 DESC;
