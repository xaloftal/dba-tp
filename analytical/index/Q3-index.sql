create index idx_commit_created_at on commit(created_at) ;
create index idx_ticket_opened_at on ticket(opened_at);
create index idx_ticket_closed_at on ticket(closed_at);
create index idx_repository_created_at on repository(created_at) ;
create index idx_user_created_at on users(created_at) ;
create index idx_star_starred_at on star(starred_at) ;