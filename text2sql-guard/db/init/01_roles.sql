CREATE ROLE agent_ro LOGIN PASSWORD 'agent_ro';
ALTER ROLE agent_ro SET statement_timeout = '5s';
ALTER ROLE agent_ro SET default_transaction_read_only = on;
ALTER ROLE agent_ro SET idle_in_transaction_session_timeout = '10s';
GRANT CONNECT ON DATABASE olist TO agent_ro;
GRANT USAGE ON SCHEMA public TO agent_ro;