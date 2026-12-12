# Alcora · Guion de la demo y video de respaldo (D6)

## Antes de presentar (checklist)

- [ ] Laptop cargada y conectada a la corriente. Notificaciones desactivadas.
- [ ] `cd frontend && npm run build && npm start` (o `npm run dev` si se está editando).
- [ ] Si la API real está lista: `make api` y `NEXT_PUBLIC_API_MODE=api` en `frontend/.env.local`. **Si no, se queda en modo mock**: la interfaz muestra «Modo demostración».
- [ ] Navegador en ventana limpia, zoom al 100 %, pantalla completa (F11).
- [ ] Archivos de demo a la mano en una carpeta del escritorio (los ficticios de `data/demo/`, Persona 3): contrato, captura del chat y fotos.
- [ ] Pulsar **Nuevo caso** para empezar en limpio.
- [ ] Video de respaldo abierto en otra pestaña o en el reproductor, pausado al inicio.

## Recorrido (80 segundos)

| # | Acción | Qué se ve | Tiempo |
|---|---|---|---|
| 1 | En el inicio, clic en **Empezar mi caso** | Chat con el saludo de Alcora | 3 s |
| 2 | Clic en el ejemplo «Me salí de mi departamento en Guadalajara…» | Alcora pide ciudad, monto y fecha | 8 s |
| 3 | Escribir: `Guadalajara, el 1 de octubre entregué las llaves` | Pide subir pruebas | 6 s |
| 4 | Arrastrar contrato, chat y fotos al chat | Miniaturas con ✓ | 8 s |
| 5 | Clic en **Ya subí mis pruebas** | Panel: clasificador → evidencia ∥ investigador legal → estratega | 15 s |
| 6 | Pestaña **Estrategia** (se abre sola) → clic en «Entrega de la vivienda» | Modal con la foto/prueba | 12 s |
| 7 | Cerrar el modal → **Aprobar estrategia** | Redactor → revisor → entrega | 12 s |
| 8 | Pestaña **Documentos** → **Ver** en la carta de requerimiento | Visor de PDF | 10 s |
| 9 | **Descargar** | Se descarga el PDF | 3 s |

**Plan B (si algo falla en vivo):** no depurar en el escenario. Decir «les muestro la grabación» y reproducir el video desde el paso donde se quedó.

**Cierre opcional (si sobra tiempo):** abrir un caso nuevo y escribir «Me despidieron sin pagarme el finiquito» para mostrar la pantalla de fuera de alcance (5 s).

## Grabar el video de respaldo

1. Windows: **Win + Alt + R** (Xbox Game Bar) graba la ventana activa. Alternativa: OBS Studio.
2. Resolución 1920×1080, navegador en pantalla completa y zoom al 100 %.
3. Seguir exactamente el recorrido de arriba, sin narración (se narra en vivo encima).
4. Duración objetivo: unos 90 s. Recortar los tiempos muertos.
5. Guardarlo como `alcora_demo_respaldo.mp4` en **dos laptops** y en una memoria USB.
   No subirlo al repo (pesa demasiado); compartirlo por la carpeta del equipo.

## Ensayos

| Ensayo | Fecha y hora | Duración | ¿Demo en vivo funcionó? | Ajustes |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |
