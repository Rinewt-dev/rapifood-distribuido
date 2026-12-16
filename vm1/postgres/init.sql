-- Se ejecuta solo la primera vez que se crea el volumen de PostgreSQL.
-- Una sola instancia con dos bases independientes, una por microservicio.
CREATE DATABASE db_negocio;
CREATE DATABASE db_reportes;
