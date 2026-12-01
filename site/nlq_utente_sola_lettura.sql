-- ============================================================================
-- Utenti MariaDB/MySQL in sola lettura per la ricerca in linguaggio naturale (NLQ)
-- ============================================================================
--
-- Serve UN UTENTE DISTINTO PER CIASCUN DATABASE:
--     produzione  ->  nlq_ro_prod
--     sviluppo    ->  nlq_ro_dev
-- Un utente unico con SELECT su entrambi i database verrebbe rifiutato dal
-- controllo di api.php e NLQ risulterebbe spento su entrambi i siti.
--
-- DA COMPLETARE PRIMA DI OGNI ESECUZIONE (tre valori, evidenziati con <<< >>>):
--   1. UTENTE:   nlq_ro_prod oppure nlq_ro_dev;
--   2. NOME_DB:  il nome del database di quel sito (SITE_DB_NAME nel suo .env);
--   3. PASSWORD: robusta e diversa fra i due utenti
--                (es. `openssl rand -base64 24` sul server).
--
-- Va eseguito con un utente amministratore, perché l'utente del database
-- creato da Plesk di solito non ha GRANT OPTION. Via SSH sul server:
--     plesk db < nlq_utente_sola_lettura.sql
-- oppure da phpMyAdmin aperto come amministratore.
--
-- Eseguirlo due volte: una per produzione, una per sviluppo.
-- Compilare una copia del file fuori dal repository (contiene la password).
-- NON usare il ruolo "Sola lettura" del pannello Plesk: concede SELECT su tutto
-- il database, compresa la tabella `leads`, e api.php in quel caso disattiva NLQ.
--
-- Poi aggiungere al .env del sito corrispondente (site/public/.env):
--     NLQ_DB_USER=<utente di quel sito>
--     NLQ_DB_PASSWORD=<la sua password>
--
-- api.php controlla a ogni richiesta NLQ (SHOW GRANTS) che l'utente abbia
-- solo SELECT su queste quattro tabelle del proprio database; altrimenti
-- risponde 503.
-- ============================================================================

CREATE USER IF NOT EXISTS '<<<UTENTE>>>'@'localhost' IDENTIFIED BY '<<<PASSWORD>>>';

-- Riallinea la password se l'utente esisteva già e imposta il limite di
-- connessioni contemporanee.
ALTER USER '<<<UTENTE>>>'@'localhost' IDENTIFIED BY '<<<PASSWORD>>>'
    WITH MAX_USER_CONNECTIONS 5;

GRANT SELECT ON `<<<NOME_DB>>>`.`enti`                 TO '<<<UTENTE>>>'@'localhost';
GRANT SELECT ON `<<<NOME_DB>>>`.`categoria_ammissioni` TO '<<<UTENTE>>>'@'localhost';
GRANT SELECT ON `<<<NOME_DB>>>`.`runts`                TO '<<<UTENTE>>>'@'localhost';
GRANT SELECT ON `<<<NOME_DB>>>`.`ripartizioni`         TO '<<<UTENTE>>>'@'localhost';

FLUSH PRIVILEGES;

-- Verifica: devono comparire solo USAGE su *.* e i quattro SELECT, tutti sullo
-- stesso database.
SHOW GRANTS FOR '<<<UTENTE>>>'@'localhost';

-- ----------------------------------------------------------------------------
-- Vecchio utente unico `nlq_ro` (versione precedente di questo script).
-- Se è stato creato, dopo aver aggiornato entrambi i .env e verificato NLQ
-- sui due siti, rimuoverlo:
--
-- DROP USER IF EXISTS 'nlq_ro'@'localhost';
-- ----------------------------------------------------------------------------
-- Controllo a posteriori (facoltativo): la cache NLQ conserva l'SQL generato.
-- Se compaiono query su tabelle diverse dalle quattro ammesse, l'esposizione
-- è già avvenuta e va valutata come possibile data breach (GDPR).
--
-- SELECT created_at, query_text, sql_generated
-- FROM `<<<NOME_DB>>>`.nlq_cache
-- WHERE sql_generated REGEXP 'leads|information_schema|nlq_|pipeline_runs|dataset_files|LOAD_FILE'
-- ORDER BY created_at DESC;
-- ----------------------------------------------------------------------------
