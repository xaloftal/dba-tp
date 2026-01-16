CREATE INDEX idx_star_user_repo ON star(username, repository_id);
  CREATE INDEX idx_star_repo_user ON star(repository_id, username);