-- DDL de la Fase 3 (docs/03-modelo-datos.md), listo para ejecutar contra el esquema `etl_visitas`.

CREATE TABLE IF NOT EXISTS visitante (
    email                 VARCHAR(254)    NOT NULL,
    fecha_primera_visita  DATE            NOT NULL,
    fecha_ultima_visita   DATE            NOT NULL,
    visitas_totales       INT UNSIGNED    NOT NULL DEFAULT 0,
    visitas_anio_actual   INT UNSIGNED    NOT NULL DEFAULT 0,
    visitas_mes_actual    INT UNSIGNED    NOT NULL DEFAULT 0,
    PRIMARY KEY (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS estadistica (
    id                  BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    archivo_origen      VARCHAR(100)    NOT NULL,
    num_linea           INT UNSIGNED    NOT NULL,
    email               VARCHAR(254)    NOT NULL,
    campo_jyv           VARCHAR(50)     NULL,
    badmail             VARCHAR(10)     NULL,
    baja                VARCHAR(10)     NULL,
    fecha_envio         DATETIME        NOT NULL,
    fecha_open          DATETIME        NULL,
    opens               INT UNSIGNED    NOT NULL DEFAULT 0,
    opens_virales       INT UNSIGNED    NOT NULL DEFAULT 0,
    fecha_click         DATETIME        NULL,
    clicks              INT UNSIGNED    NOT NULL DEFAULT 0,
    clicks_virales      INT UNSIGNED    NOT NULL DEFAULT 0,
    links               TEXT            NULL,
    ips                 TEXT            NULL,
    navegadores         VARCHAR(255)    NULL,
    plataformas         VARCHAR(255)    NULL,
    fecha_carga         TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_email (email),
    INDEX idx_archivo_origen (archivo_origen)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS errores (
    id                  BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    archivo_origen      VARCHAR(100)    NOT NULL,
    num_linea           INT UNSIGNED    NOT NULL,
    contenido_crudo     TEXT            NOT NULL,
    tipo_error          ENUM('EMAIL_INVALIDO','FECHA_INVALIDA','CAMPO_NUMERICO_INVALIDO','COLUMNAS_INSUFICIENTES','OTRO') NOT NULL,
    detalle_error       VARCHAR(500)    NOT NULL,
    fecha_proceso       TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_archivo_origen (archivo_origen),
    INDEX idx_tipo_error (tipo_error)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS control_carga (
    id                  BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    nombre_archivo      VARCHAR(100)    NOT NULL,
    hash_contenido      CHAR(64)        NULL,
    estado              ENUM('EN_PROCESO','COMPLETADO','RECHAZADO_LAYOUT','ERROR_INFRA','ALERTA_TASA_ERROR') NOT NULL,
    fecha_inicio        TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_fin           TIMESTAMP       NULL,
    filas_leidas        INT UNSIGNED    NULL,
    filas_validas       INT UNSIGNED    NULL,
    filas_error         INT UNSIGNED    NULL,
    tasa_error          DECIMAL(5,2)    NULL,
    mensaje             VARCHAR(500)    NULL,
    INDEX idx_nombre_archivo (nombre_archivo),
    INDEX idx_estado (estado)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
