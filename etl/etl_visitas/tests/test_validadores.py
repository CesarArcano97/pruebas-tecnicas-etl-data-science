from etl_visitas.modelos import TipoError
from etl_visitas.validadores import validar_fila, validar_layout


def test_layout_valido_ignora_nombre_de_columna_2():
    for col2 in ["jk", "jyv", "fgh"]:
        header = ["email", col2, "Badmail", "Baja", "Fecha envio", "Fecha open",
                  "Opens", "Opens virales", "Fecha click", "Clicks", "Clicks virales",
                  "Links", "IPs", "Navegadores", "Plataformas"]
        resultado = validar_layout(header)
        assert resultado.es_valido, f"col2='{col2}' debería ser válido: {resultado.motivo}"


def test_layout_invalido_columna_2_vacia():
    header = ["email", "", "Badmail", "Baja", "Fecha envio", "Fecha open",
              "Opens", "Opens virales", "Fecha click", "Clicks", "Clicks virales",
              "Links", "IPs", "Navegadores", "Plataformas"]
    resultado = validar_layout(header)
    assert not resultado.es_valido


def test_layout_invalido_numero_de_columnas():
    resultado = validar_layout(["email", "Badmail"])
    assert not resultado.es_valido
    assert "columnas" in resultado.motivo


def test_layout_invalido_nombre_de_columna_fija_incorrecto():
    header = ["email", "jk", "BadmailXXX", "Baja", "Fecha envio", "Fecha open",
              "Opens", "Opens virales", "Fecha click", "Clicks", "Clicks virales",
              "Links", "IPs", "Navegadores", "Plataformas"]
    resultado = validar_layout(header)
    assert not resultado.es_valido


def _fila_base():
    return ["irmis_20@yahoo.com", "", "", "", "08/02/2013 18:30", "-", "0", "0",
            "-", "0", "0", "-", "-", "-", "-"]


def test_fila_valida():
    resultado = validar_fila(_fila_base())
    assert resultado.es_valida
    assert resultado.fila.email == "irmis_20@yahoo.com"
    assert resultado.fila.fecha_open is None
    assert resultado.fila.clicks == 0


def test_fila_con_ips_multiples_entre_comillas():
    # Simula lo que csv.reader ya resolvió para "65.49.14.78,65.49.14.93"
    campos = ["alexa_ek@yahoo.com", "", "", "", "08/02/2013 18:30", "08/02/2013 11:46",
              "2", "1", "-", "0", "0", "-", "65.49.14.78,65.49.14.93", "IE 9.0", "Win7"]
    resultado = validar_fila(campos)
    assert resultado.es_valida
    assert resultado.fila.ips == "65.49.14.78,65.49.14.93"


def test_fila_email_invalido():
    campos = _fila_base()
    campos[0] = "no-es-un-email"
    resultado = validar_fila(campos)
    assert not resultado.es_valida
    assert resultado.tipo_error == TipoError.EMAIL_INVALIDO


def test_fila_fecha_invalida():
    campos = _fila_base()
    campos[4] = "2013-02-08 18:30"  # formato incorrecto
    resultado = validar_fila(campos)
    assert not resultado.es_valida
    assert resultado.tipo_error == TipoError.FECHA_INVALIDA


def test_fila_campo_numerico_invalido():
    campos = _fila_base()
    campos[6] = "no-numero"
    resultado = validar_fila(campos)
    assert not resultado.es_valida
    assert resultado.tipo_error == TipoError.CAMPO_NUMERICO_INVALIDO


def test_fila_columnas_insuficientes():
    resultado = validar_fila(["solo", "tres", "campos"])
    assert not resultado.es_valida
    assert resultado.tipo_error == TipoError.COLUMNAS_INSUFICIENTES
