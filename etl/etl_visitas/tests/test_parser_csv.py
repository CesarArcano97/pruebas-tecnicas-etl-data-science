from etl_visitas.parser_csv import leer_filas_crudas


def test_parsea_campo_con_comillas_y_comas_embebidas(tmp_path):
    ruta = tmp_path / "muestra.txt"
    ruta.write_text(
        'email,jk,Badmail,Baja,Fecha envio,Fecha open,Opens,Opens virales,Fecha click,'
        'Clicks,Clicks virales,Links,IPs,Navegadores,Plataformas\n'
        'klw_79@yahoo.com,,,,08/02/2013 18:30,12/02/2013 09:54,3,1,-,0,0,-,'
        '"148.202.16.130,187.163.25.122","IE 9.0,","Win7,unknown"\n',
        encoding="utf-8",
    )

    filas = list(leer_filas_crudas(str(ruta)))
    assert len(filas) == 2

    num_linea, campos, cruda = filas[1]
    assert num_linea == 2
    assert len(campos) == 15
    assert campos[12] == "148.202.16.130,187.163.25.122"
    assert campos[13] == "IE 9.0,"
    assert campos[14] == "Win7,unknown"


def test_numero_de_linea_coincide_con_el_archivo(tmp_path):
    ruta = tmp_path / "muestra.txt"
    ruta.write_text("header\nlinea1\nlinea2\nlinea3\n", encoding="utf-8")

    numeros = [num for num, _, _ in leer_filas_crudas(str(ruta))]
    assert numeros == [1, 2, 3, 4]
