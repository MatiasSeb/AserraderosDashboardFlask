-- La base de la app la crea MYSQL_DATABASE; aquí se agrega la del aserradero.
CREATE DATABASE IF NOT EXISTS planta CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
GRANT ALL PRIVILEGES ON planta.* TO 'aserraderos'@'%';
FLUSH PRIVILEGES;
