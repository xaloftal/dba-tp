-- ----------------------------------------------------------------------------
-- 1. Adicionar coluna tsvector materializada
-- ----------------------------------------------------------------------------

-- Adicionar coluna para armazenar o vetor de pesquisa pré-processado
ALTER TABLE repository 
ADD COLUMN IF NOT EXISTS description_tsv tsvector;

-- ----------------------------------------------------------------------------
-- 2. Povoar coluna com dados existentes
-- ----------------------------------------------------------------------------

-- Calcular tsvector para todas as descrições existentes
UPDATE repository
SET description_tsv = to_tsvector('english', COALESCE(description, ''));

-- ----------------------------------------------------------------------------
-- 3. Criar índice GIN para pesquisa rápida
-- ----------------------------------------------------------------------------

-- GIN (Generalized Inverted Index) é otimizado para full-text search
CREATE INDEX IF NOT EXISTS idx_repository_description_tsv 
ON repository USING GIN(description_tsv);

-- ----------------------------------------------------------------------------
-- 4. Trigger para manter coluna sincronizada automaticamente
-- ----------------------------------------------------------------------------

-- Função trigger que atualiza description_tsv quando description muda
CREATE OR REPLACE FUNCTION update_repository_description_tsv()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.description_tsv := to_tsvector('english', COALESCE(NEW.description, ''));
    RETURN NEW;
END;
$$;

-- Aplicar trigger em INSERT e UPDATE
CREATE TRIGGER trg_update_repository_description_tsv
BEFORE INSERT OR UPDATE OF description ON repository
FOR EACH ROW
EXECUTE FUNCTION update_repository_description_tsv();





-- Estatísticas
ANALYZE repository;


-- ============================================================================
-- ALTERAÇÃO NO CÓDIGO JAVA (Workload.java)
-- ============================================================================
-- No método prepareStatements(), substituir:
--
-- searchRepositoryByDescription = conn.prepareStatement("""
--     select id, name, owner, description
--     from repository
--     where to_tsvector('english', description) @@ to_tsquery('english', ?)
--     limit 100
-- """);
--
-- POR (versão simples):
--
-- searchRepositoryByDescription = conn.prepareStatement("""
--     select id, name, owner, description
--     from repository
--     where description_tsv @@ to_tsquery('english', ?)
--     limit 100
-- """);

-- DROP TRIGGER IF EXISTS trg_update_repository_description_tsv ON repository;
-- DROP FUNCTION IF EXISTS update_repository_description_tsv();
-- DROP INDEX IF EXISTS idx_repository_description_tsv;
-- ALTER TABLE repository DROP COLUMN IF EXISTS description_tsv;
