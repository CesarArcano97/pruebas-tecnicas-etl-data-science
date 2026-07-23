# Checklist — día de la entrevista

## La noche antes

- [ ] Repasar `00_narrativa_maestra.md` en voz alta una vez, con cronómetro
- [ ] Repasar los resúmenes de `01_etl_instrucciones_claude.md` y
      `02_ds_instrucciones_claude.md` (las respuestas cortas a preguntas
      anticipadas) — no el código completo de nuevo
- [ ] Verificar que `slides_etl.pdf` y `slides_ds.pdf` compilen sin errores
- [ ] Correr `pytest -q` en el ETL y confirmar 22/22 en verde; guardar el
      output en un `.txt` como respaldo por si el entorno falla mañana
- [ ] Correr los notebooks finales de DS una vez más y confirmar que las
      cifras coincidan con el PDF (silhouette, ARI, PR-AUC)
- [ ] Dormir. En serio — más rinde una noche de sueño que una hora extra de
      repaso a las 2am.

## 30-60 min antes

- [ ] Cerrar Slack, correo, y cualquier app con notificaciones; silenciar el
      celular físicamente (no solo modo avión visual — apágalo o ponlo lejos)
- [ ] Abrir VSCode, aumentar tamaño de fuente (14-16pt), cerrar paneles/tabs
      que no vas a usar
- [ ] Abrir en orden, en pestañas, los archivos que vas a mostrar (ETL
      primero, luego DS) para no buscar nada en vivo
- [ ] Abrir terminal ya posicionada en la carpeta correcta (`etl_visitas/`)
      lista para correr `pytest -q`
- [ ] Tener a la mano (segunda pantalla o impreso) `00_narrativa_maestra.md`
      y las respuestas cortas a preguntas anticipadas
- [ ] Probar audio y cámara con 10 min de margen, no al conectarte
- [ ] Agua cerca. Ir al baño antes. Cosas básicas que se olvidan bajo presión.

## Justo antes de empezar a compartir pantalla

- [ ] Verificar qué ventana vas a compartir (pantalla completa vs. ventana
      específica) — comparte solo lo necesario, no todo tu escritorio
- [ ] Un respiro largo. Recordar: ya pasaste la primera etapa, esta prueba ya
      demostró que el trabajo es sólido — esta sesión es sobre comunicarlo,
      no sobre volver a demostrar que sabes hacer el trabajo.

## Recordatorios de mentalidad para durante la sesión

- Si algo falla en vivo: no te disculpes de más, sigue adelante con el plan B
- Si te preguntan algo que no sabes: es más fuerte decir "no estoy seguro,
  pero así lo investigaría" que inventar una respuesta
- Habla más lento de lo que se siente natural
- Pausa después de cada punto importante — no llenes el silencio
- Cada 3-5 min, verifica que sigan contigo antes de avanzar
