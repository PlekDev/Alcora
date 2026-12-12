# Alcora · Guion del pitch v1

**Duración objetivo:** 3:00 como máximo (unas 400 palabras habladas a ritmo tranquilo).
**Formato:** una persona narra y otra opera la demo en vivo.
**Regla:** las cifras van **entre corchetes** hasta tener datos verificados (tarea B6 de Persona 2 y fuentes oficiales). No se dice ninguna cifra que no tenga fuente.

---

## 0:00 – 0:25 · El problema (gancho)

> Imaginen a Ana. Se salió de su departamento en Guadalajara hace dos meses. Lo entregó limpio, con fotos. Su arrendador no le regresa los **doce mil pesos** de depósito y ya ni le contesta.
>
> Ana tiene la razón y tiene las pruebas. Lo que no tiene es saber **qué escribir, a quién y en qué orden**. Y pagar asesoría legal privada por un caso de doce mil pesos suele absorber buena parte de lo que quiere recuperar.
>
> Así que hace lo que hace casi todo el mundo: **nada**.

*(Pantalla: inicio de Alcora.)*

## 0:25 – 0:45 · La solución

> Alcora es un asistente de autogestión legal. Le cuentas tu problema como se lo contarías a una amistad, subes tus pruebas y sales con tu **reclamación lista para presentar**: carta, cronología con anexos y, si aplica, el borrador de tu queja.
>
> Hoy cubrimos tres casos muy comunes: **depósitos de renta en Jalisco**, **problemas de compra ante Profeco** y **pago de servicios u honorarios en Jalisco**.

## 0:45 – 2:05 · Demo en vivo (80 s)

*(Quien opera sigue `pitch/demo.md`. Quien narra comenta.)*

1. **Chat (15 s).** «Ana escribe lo que pasó. Alcora le pregunta solo lo que falta: ciudad, monto, fecha.»
2. **Pruebas (10 s).** «Sube el contrato, el chat con su arrendador y las fotos.»
3. **Agentes (20 s).** «Aquí está lo distinto: no es un solo chatbot. Son **ocho agentes**, cada uno con un trabajo. El clasificador confirma que es un caso de renta. El analista de evidencia lee los archivos y saca fechas y montos. Al mismo tiempo, el investigador legal busca en una **base legal verificada**: solo cita lo que está en la base, nunca de memoria.»
4. **Cronología (15 s).** «Cada hecho está ligado a su prueba. Toco "Entrega de la vivienda" y aparece la foto. Si algo no tiene prueba, Alcora no lo afirma.»
5. **Aprobación (10 s).** «El estratega propone la ruta: carta, conciliación y, si no hay acuerdo, la vía civil. **Ana decide**: aprueba o pide ajustes.»
6. **Entrega (10 s).** «El revisor comprueba fechas y montos, y aquí está su carta en PDF, con anexos numerados.»

## 2:05 – 2:30 · Por qué confiar

> Tres decisiones de diseño:
>
> - **Python decide, el modelo redacta.** Fechas, plazos y montos se calculan en código, no los adivina la IA.
> - **Toda cita legal tiene fuente oficial**, y un agente revisor rechaza cualquier borrador con una cita que no exista.
> - **Sabemos decir que no.** Si tu caso es laboral, familiar o penal, Alcora te lo dice y te manda con quien sí puede ayudarte.
>
> En nuestra evaluación, Alcora clasificó correctamente **12 de 12 casos de prueba** (B6), con el 100 % de citas respaldadas en la base legal verificada.

## 2:30 – 2:50 · Impacto y siguiente paso

> En México, miles de conflictos cotidianos no se reclaman por falta de orientación clara. Tan solo en 2024, Profeco recibió **89,618 quejas** de consumidores (fuente: gob.mx/profeco).
>
> Cada caso nuevo es una plantilla más y una base legal más, no un producto nuevo. Lo siguiente: más estados y más tipos de reclamo, de la mano de clínicas jurídicas universitarias.

## 2:50 – 3:00 · Cierre

> Alcora no sustituye a un abogado. **Hace que no lo necesites para lo que no debería costarte uno.**
>
> Ana ya tiene su carta. Gracias.

---

## Notas para ensayar

- Leerlo en voz alta con cronómetro (meta: 2:50, para dejar margen).
- Si la demo en vivo falla: decir «les muestro la grabación» y pasar al video de respaldo **sin disculparse más de una frase**.
- No leer las diapositivas; mirar al jurado durante el gancho y el cierre.
- Términos a evitar: «nodo», «grafo», «RAG», «LLM». Decir «agentes», «base legal verificada», «el modelo».

## Pendientes antes de la versión final

- [x] Sustituir todas las `[cifra: …]` por datos con fuente, o quitar la frase.
- [x] Confirmar con Persona 2 el resultado de `make evaluar` (B6: 12/12).
- [x] Confirmar con Persona 3 que el PDF de la demo incluye anexos numerados y el aviso legal.
- [ ] Ensayo 1 · Ensayo 2 · Ensayo 3 con la demo real (D6).
