-- ============================================================================
-- MIGRAÇÃO 012: correção da linha 368 da TACO e checagens de consistência
--               aprovadas na issue #23 (implementação da issue #55)
-- DATA: 29/11/2026 · Responsável: Davi Rodrigues (R4 — Engenheiro de Dados)
-- DEPENDE DA 007 (carga dos 597 alimentos da TACO).
--
-- 1. AUDITORIA NO PDF OFICIAL DA TACO (4ª ed. revisada e ampliada, NEPA/UNICAMP):
--    - Conferidas as linhas 364 a 373 na Tabela 1 (pág. 48 / PDF pág. 51) e na
--      Tabela 2 de ácidos graxos (pág. 82 / PDF pág. 85).
--    - NÃO houve erro de extração nem deslocamento de linha em 007_carga_taco.sql:
--      todas as linhas vizinhas (364–373) coincidem com o PDF em ambas as tabelas.
--    - A inconsistência está no próprio PDF publicado da TACO 4ª edição para o
--      código 368 ("Carne, bovina, maminha, grelhada"):
--        * Tabela 1 (centesimal): umidade 65,3 g; energia 153 kcal (641 kJ);
--          proteína 30,7 g; lipídios 2,4 g; carboidrato 0,0 g; cinzas 1,4 g.
--          (Soma = 99,8 g/100 g; Atwater = 4*30,7 + 9*2,4 = 144,4 kcal — coerente.)
--        * Tabela 2 (ácidos graxos): saturados 9,7 g; monoinsaturados 7,7 g;
--          poli-insaturados 0,2 g (soma = 17,6 g, fisicamente impossível para
--          lipidios_g = 2,4 g e para a fração restante de 100 g).
--    - Como o projeto proíbe inventar ou estimar valores nutricionais ausentes de
--      errata oficial, saturados_g do código 368 passa para NULL, preservando a
--      composição centesimal coerente da Tabela 1.
--
-- 2. RESTRIÇÕES APROVADAS PARA taco_alimentos (Issue #23, 24/11/2026):
--    - chk_taco_saturados_le_lipidios: saturados_g <= lipidios_g (ignora NULL)
--    - chk_taco_soma_macros_le_100:    carboidrato_g + proteina_g + lipidios_g <= 100 (ignora NULL)
--    A correção do código 368 roda ANTES da criação das constraints.
--
-- 3. DECISÃO PARA produtos_lidos (Issue #23 — NÃO ativar CHECKs extras no banco):
--    - As restrições comentadas em migrations/003_cache.sql não foram aprovadas
--      como CHECK no banco porque produtos_lidos armazena valores confirmados
--      pelo usuário e restrições rígidas quebrariam requisições válidas.
--    - migrations/003_cache.sql não foi editada (migração já aplicada); a nota
--      fica registrada aqui e no COMMENT ON TABLE produtos_lidos.
--
-- Não edita migrações anteriores. Idempotente: pode rodar mais de uma vez.
-- ============================================================================

-- 1. Corrigir código 368 ("Carne, bovina, maminha, grelhada") ANTES dos CHECKs
UPDATE taco_alimentos
SET
    saturados_g = NULL,
    atualizado_em = CURRENT_TIMESTAMP
WHERE codigo_taco = '368'
  AND saturados_g IS NOT NULL
  AND lipidios_g IS NOT NULL
  AND saturados_g > lipidios_g;

-- 2. Adicionar restrições CHECK aprovadas na issue #23 de forma idempotente
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'chk_taco_saturados_le_lipidios'
          AND conrelid = 'taco_alimentos'::regclass
    ) THEN
        ALTER TABLE taco_alimentos
            ADD CONSTRAINT chk_taco_saturados_le_lipidios
            CHECK (saturados_g IS NULL OR lipidios_g IS NULL OR saturados_g <= lipidios_g);
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'chk_taco_soma_macros_le_100'
          AND conrelid = 'taco_alimentos'::regclass
    ) THEN
        ALTER TABLE taco_alimentos
            ADD CONSTRAINT chk_taco_soma_macros_le_100
            CHECK (
                carboidrato_g IS NULL
                OR proteina_g IS NULL
                OR lipidios_g IS NULL
                OR (carboidrato_g + proteina_g + lipidios_g <= 100.00)
            );
    END IF;
END
$$;

-- 3. Registrar no catálogo do PostgreSQL a decisão da issue #23 para produtos_lidos
--    (restrições extras comentadas em 003_cache.sql permanecem desativadas no banco)
COMMENT ON TABLE produtos_lidos IS
    'Cache de produtos lidos. Regra nº 6: NUNCA afirmar livre de alergênicos. LGPD: sem fotos nem perfil de saúde sem consentimento. Decisão issue #23: restrições extras comentadas em 003_cache.sql não são ativadas no banco (valores confirmados pelo usuário; checagens extras atuam como aviso no OCR).';
