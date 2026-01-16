

-- Índice para ordenação por created_at (usado em getRepositoriesByLanguage)
CREATE INDEX IF NOT EXISTS idx_repository_created_at 
ON repository(created_at DESC);

-- Índice para ordenação por pushed_at (usado em getUserRepositories)
CREATE INDEX IF NOT EXISTS idx_repository_pushed_at 
ON repository(pushed_at DESC);

-- Índice composto para queries que filtram por owner e ordenam por pushed_at
CREATE INDEX IF NOT EXISTS idx_repository_owner_pushed_at 
ON repository(owner, pushed_at DESC);

-- ----------------------------------------------------------------------------
-- Índices para tabelas de relação (joins)
-- ----------------------------------------------------------------------------

-- Índice para joins em repository_languages
CREATE INDEX IF NOT EXISTS idx_repository_languages_repo_id 
ON repository_languages(repository_id);

CREATE INDEX IF NOT EXISTS idx_repository_languages_lang_id 
ON repository_languages(language_id);

-- Índice para joins em repository_topics
CREATE INDEX IF NOT EXISTS idx_repository_topics_repo_id 
ON repository_topics(repository_id);

CREATE INDEX IF NOT EXISTS idx_repository_topics_topic_id 
ON repository_topics(topic_id);

-- Índice para joins em repository_license
CREATE INDEX IF NOT EXISTS idx_repository_license_repo_id 
ON repository_license(repository_id);

CREATE INDEX IF NOT EXISTS idx_repository_license_license_id 
ON repository_license(license_id);

-- ----------------------------------------------------------------------------
-- Índices para tabela commit
-- ----------------------------------------------------------------------------

-- Índice para agregações e latest commit (usado em getRepositoryPage)
CREATE INDEX IF NOT EXISTS idx_commit_repository_id 
ON commit(repository_id);

-- Índice composto para obter último commit ordenado por created_at
CREATE INDEX IF NOT EXISTS idx_commit_repo_created_at 
ON commit(repository_id, created_at DESC);

-- ----------------------------------------------------------------------------
-- Índices para tabela star
-- ----------------------------------------------------------------------------

-- Índice para agregações de stars por repositório
CREATE INDEX IF NOT EXISTS idx_star_repository_id 
ON star(repository_id);

-- Índice composto para evitar duplicados (se não existir unique constraint)
CREATE INDEX IF NOT EXISTS idx_star_repo_username 
ON star(repository_id, username);

-- ----------------------------------------------------------------------------
-- Índices para tabela ticket
-- ----------------------------------------------------------------------------

-- Índice para queries que filtram por status='open' (usado em populateIds)
CREATE INDEX IF NOT EXISTS idx_ticket_status 
ON ticket(status);

-- Índice composto para queries que filtram por repository_id e status
CREATE INDEX IF NOT EXISTS idx_ticket_repo_status 
ON ticket(repository_id, status);

-- Índice para ordenação por opened_at (queries temporais)
CREATE INDEX IF NOT EXISTS idx_ticket_opened_at 
ON ticket(opened_at DESC);

-- ----------------------------------------------------------------------------
-- Índices para tabela users
-- ----------------------------------------------------------------------------

-- Username já deve ser PK ou ter índice único, mas garantir index para joins
CREATE INDEX IF NOT EXISTS idx_users_username 
ON users(username);

-- ----------------------------------------------------------------------------
-- Análise e atualização de estatísticas
-- ----------------------------------------------------------------------------

-- Atualizar estatísticas para o otimizador usar os novos índices
ANALYZE repository;
ANALYZE repository_languages;
ANALYZE repository_topics;
ANALYZE repository_license;
ANALYZE commit;
ANALYZE star;
ANALYZE ticket;
ANALYZE users;


-- DROP INDEX IF EXISTS idx_repository_created_at;
-- DROP INDEX IF EXISTS idx_repository_pushed_at;
-- DROP INDEX IF EXISTS idx_repository_owner_pushed_at;
-- DROP INDEX IF EXISTS idx_repository_languages_repo_id;
-- DROP INDEX IF EXISTS idx_repository_languages_lang_id;
-- DROP INDEX IF EXISTS idx_repository_topics_repo_id;
-- DROP INDEX IF EXISTS idx_repository_topics_topic_id;
-- DROP INDEX IF EXISTS idx_repository_license_repo_id;
-- DROP INDEX IF EXISTS idx_repository_license_license_id;
-- DROP INDEX IF EXISTS idx_commit_repository_id;
-- DROP INDEX IF EXISTS idx_commit_repo_created_at;
-- DROP INDEX IF EXISTS idx_star_repository_id;
-- DROP INDEX IF EXISTS idx_star_repo_username;
-- DROP INDEX IF EXISTS idx_ticket_status;
-- DROP INDEX IF EXISTS idx_ticket_repo_status;
-- DROP INDEX IF EXISTS idx_ticket_opened_at;
-- DROP INDEX IF EXISTS idx_users_username;
