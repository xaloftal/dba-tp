-- ----------------------------------------------------------------------------
-- 1. Criar tabela para manter próximo ticket_id por repositório
-- ----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS ticket_sequence (
    repository_id INTEGER PRIMARY KEY REFERENCES repository(id),
    next_ticket_id INTEGER NOT NULL DEFAULT 1
);


-- ----------------------------------------------------------------------------
-- 2. Povoar tabela com valores atuais (executar UMA VEZ no setup)
-- ----------------------------------------------------------------------------

-- Inserir um registo por repositório com o próximo ticket_id disponível
INSERT INTO ticket_sequence (repository_id, next_ticket_id)
SELECT 
    r.id,
    COALESCE((SELECT MAX(t.ticket_id) + 1 FROM ticket t WHERE t.repository_id = r.id), 1)
FROM repository r
ON CONFLICT (repository_id) DO NOTHING;

-- Para repositórios criados no futuro, garantir que há entrada
-- (pode ser feito via trigger ou no código da aplicação)

-- ----------------------------------------------------------------------------
-- 3. Função para obter próximo ticket_id de forma atómica
-- ----------------------------------------------------------------------------

CREATE OR REPLACE FUNCTION get_next_ticket_id(p_repository_id INTEGER)
RETURNS INTEGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_ticket_id INTEGER;
BEGIN
    -- Atualizar e retornar o próximo ticket_id de forma atómica
    UPDATE ticket_sequence
    SET next_ticket_id = next_ticket_id + 1
    WHERE repository_id = p_repository_id
    RETURNING next_ticket_id - 1 INTO v_ticket_id;
    
    -- Se não existe entrada para este repositório, criar
    IF v_ticket_id IS NULL THEN
        INSERT INTO ticket_sequence (repository_id, next_ticket_id)
        VALUES (p_repository_id, 2)
        ON CONFLICT (repository_id) DO UPDATE 
            SET next_ticket_id = ticket_sequence.next_ticket_id + 1
        RETURNING next_ticket_id - 1 INTO v_ticket_id;
    END IF;
    
    RETURN v_ticket_id;
END;
$$;

-- ----------------------------------------------------------------------------
-- 4. Query otimizada para createTicket (usar no código Java)
-- ----------------------------------------------------------------------------

-- ANTES (atual):
-- insert into ticket (repository_id, ticket_id, created_by, type, status, opened_at, closed_at, title, data)
-- select ?,
--     (select coalesce(max(ticket_id) + 1, 1) from ticket where repository_id = ?),
--     ?, ?, 'open', now(), null, ?, ?

-- DEPOIS (otimizado):
-- insert into ticket (repository_id, ticket_id, created_by, type, status, opened_at, closed_at, title, data)
-- values (?, get_next_ticket_id(?), ?, ?, 'open', now(), null, ?, ?)


-- ----------------------------------------------------------------------------
-- 5. Trigger para manter ticket_sequence sincronizada (OPCIONAL)
-- ----------------------------------------------------------------------------
-- Se tickets forem criados por outros meios (bulk imports, migrações),
-- este trigger mantém a tabela sincronizada.

CREATE OR REPLACE FUNCTION sync_ticket_sequence()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO ticket_sequence (repository_id, next_ticket_id)
    VALUES (NEW.repository_id, NEW.ticket_id + 1)
    ON CONFLICT (repository_id) DO UPDATE
        SET next_ticket_id = GREATEST(ticket_sequence.next_ticket_id, EXCLUDED.next_ticket_id);
    RETURN NEW;
END;
$$;

-- Aplicar trigger apenas se necessário (pode adicionar overhead)
-- CREATE TRIGGER trg_sync_ticket_sequence
-- AFTER INSERT ON ticket
-- FOR EACH ROW
-- EXECUTE FUNCTION sync_ticket_sequence();



-- DROP TRIGGER IF EXISTS trg_sync_ticket_sequence ON ticket;
-- DROP FUNCTION IF EXISTS sync_ticket_sequence();
-- DROP FUNCTION IF EXISTS get_next_ticket_id(INTEGER);
-- DROP TABLE IF EXISTS ticket_sequence;
