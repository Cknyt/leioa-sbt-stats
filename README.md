# Leioa SBT Stats

Análisis estadístico de los partidos del **Leioa SBT** (senior masculino) a partir de los datos públicos que publica la Federación Vasca de Baloncesto en [basketbasko.com](https://basketbasko.com).

## Competición

- **Liga:** Primera División Masculina del País Vasco — "1ª Mas-Liga Regular - Único" (14 equipos, 26 jornadas).
- **Ámbito:** autonómico (pendiente de confirmar con el entrenador).
- **Grupo:** <https://basketbasko.com/es/group/?id=2876&round=1>

## Objetivo

Averiguar qué métricas se pueden obtener de los datos públicos de cada partido y hasta qué punto son fiables para que el cuerpo técnico tome decisiones:

- **Básicas:** puntos, tiros de campo y libres, rebotes, asistencias, pérdidas, recuperaciones, faltas, valoración.
- **Avanzadas:** posesiones, ritmo, eficiencia ofensiva y defensiva, Four Factors, TS%, eFG%, porcentaje de uso.
- **De jugada a jugada:** quintetos en pista, +/- por jugador y por quinteto, rachas de anotación y mapa de tiros.

## Fuentes de datos

Cada partido publica un resumen por equipo y por cuartos, el box score por jugador, el mapa de tiros y el jugada a jugada con los cambios. La web obtiene esos datos en formato JSON de los servicios de Optimal Way Consulting (ficha del partido, jugada a jugada y estadísticas con las coordenadas de cada tiro).

Partido de ejemplo: [Leioa SBT 76-70 Easo Basket](https://basketbasko.com/es/match/?id=99138&tab=1).

## Limitaciones conocidas

- Los datos se anotan a mano en la mesa de anotación, así que puede haber errores.
- Se creía que los tapones no se registraban, pero en el primer partido revisado (99138) sí aparecen. Queda pendiente confirmarlo con más partidos.
- Parte de los rebotes, pérdidas y recuperaciones se anotan "de equipo", sin jugador: el total del equipo es mayor que la suma de sus jugadores.
- En los 14 partidos de las dos primeras jornadas de la liga no hay errores en los datos, solo 12 avisos de anotación (cambios sin anotar, faltas técnicas que no aparecen en el jugada a jugada).
- La muestra es pequeña (26 jornadas por temporada), por lo que muchas métricas tendrán mucha variabilidad.

## Puesta en marcha

Hace falta tener instalado [uv](https://docs.astral.sh/uv/). Para crear el entorno con todas las dependencias:

```bash
uv sync
```

Para comprobar que todo funciona:

```bash
uv run python -m pytest
```

## Descargar los partidos

Descarga las estadísticas y el jugada a jugada de todos los partidos ya jugados **de la liga** (para el scouting de rivales) en `data/raw/`, y los próximos partidos del Leioa SBT en `data/raw/upcoming.json`. Los partidos que ya están descargados no se vuelven a pedir, así que basta con ejecutarlo después de cada jornada:

```bash
uv run python -m leioa_stats.download
```

## Validar los datos

Comprueba, partido a partido, si el jugada a jugada cuadra con el box score: marcador, totales de cada estadística, tapones, minutos, mapa de tiros y quintetos en pista. Cada incidencia se clasifica como **error** (los datos se contradicen), **aviso** (probable error de anotación en la mesa) o **info** (diferencia esperada, como los rebotes de equipo):

```bash
uv run python -m leioa_stats.validate
```

## Métricas básicas y de tiro

Muestra las métricas de la temporada del equipo (frente a sus rivales), de cada jugador y por zonas de tiro, y guarda las tablas en `data/processed/` (CSV):

```bash
uv run python -m leioa_stats.metrics
```

- **Tiro:** TC%, T2%, T3%, T1%, eFG% = (TCM + 0,5 × T3M) / TCA y TS% = PTS / (2 × (TCA + 0,44 × T1A)).
- **Producción:** medias por partido y por 40 minutos.
- **Zonas:** cerca del aro (< 3 m), media distancia, triple de esquina y triple frontal, calculadas a partir de las coordenadas del mapa de tiros.
- **Avanzadas** (estimaciones; fórmulas en `metrics/advanced.py`):
  - Posesiones = TCA + 0,44 × T1A - RO + PER, con la media de los dos equipos.
  - Ritmo = posesiones por 40 minutos.
  - Eficiencia ofensiva y defensiva = puntos anotados y recibidos por 100 posesiones.
  - Four Factors = eFG%, PER%, RO% y TL/TC, del equipo y de sus rivales.
  - % de uso de cada jugador.
- **Quintetos y +/-** (reconstruidos con el jugada a jugada; detalle en `metrics/lineups.py`): minutos, +/- y eficiencia de cada quinteto, y +/- y on/off de cada jugador (diferencia por 100 posesiones con él en pista y en el banquillo). El +/- coincide con el que calcula la federación.
- **Por cuartos** (`metrics/quarters.py`): puntos anotados y encajados, acierto de 2, de 3 y cerca del aro, pérdidas propias y forzadas, y faltas de cada cuarto. Sale del box score de cada cuarto, que suma lo mismo que el del partido.
- **Origen de los puntos** (estimación con el jugada a jugada; detalle en `metrics/origins.py`): puntos de 2ª oportunidad (tras rebote ofensivo), tras pérdida del rival y de contraataque (en los 8 segundos siguientes a un rebote defensivo o un robo), a favor y en contra, y puntos por rebote ofensivo.
- **Confianza** (`metrics/confidence.py`): cada conclusión dice cuánto se aleja de la media de la liga en errores estándar. Alta con 2 o más, media entre 1,5 y 2; por debajo no se muestra. Los porcentajes de tiro de los jugadores se encogen hacia la media de la liga (o hacia su historial, si hay temporadas pasadas descargadas) antes de aplicar los umbrales. Quintetos, parejas y on/off solo dan eficiencia con 100 posesiones o más.
- **Rotación y disponibilidad** (`metrics/rotation.py`): minutos de cada jugador por jornada, mapa de en qué minutos juega cada uno, titulares y quién cierra los partidos.
- **Balón y pase** (`metrics/turnovers.py`, `metrics/assists.py`, `metrics/fouls.py`): pérdidas con robo, por falta en ataque y otras; conexiones de pase y % de canastas asistidas; problemas de faltas por jugador y minutos en bonus por cuarto.
- **Ajuste por rival y pista, forma y pronóstico** (`metrics/adjusted.py`): neto ajustado por la calidad de los rivales y por jugar en casa o fuera, flecha de forma de los 3 últimos partidos y pronóstico orientativo con probabilidad de victoria.
- **Parejas, tríos, minutos de la basura, finales apretados y tiempos muertos** (`metrics/lineups.py`, `metrics/clutch.py`).
- **Jugadores parecidos** (`metrics/similarity.py`): a qué jugador nuestro se parece cada rival por su papel (uso, reparto de tiros, rebote, pase...), no por su acierto.

## Web

Genera una web estática en `site/`, pensada para verse en el móvil y en el ordenador. El menú tiene cinco páginas: **Resumen**, **Previa** (la del próximo rival), **Jugadores**, **Partidos** y **Liga** (clasificación avanzada, con enlace a la comparativa y a cada equipo). Cada página empieza por lo que más se usa; el resto va en secciones plegables, con un índice "En esta página" arriba. En el móvil, las tablas anchas enseñan las primeras columnas y un botón para ver todas. La previa se puede imprimir (sin menú ni glosario). Las fuentes (Barlow, licencia SIL OFL, en `static/fonts/`) y la librería de gráficos se sirven desde el propio hosting: ninguna página hace peticiones a otros servidores. Tiene una página de temporada (con el próximo partido y la clasificación avanzada de la liga), una por cada partido del Leioa y una de **scouting por cada equipo**: dónde es fuerte frente a la media de la liga, sus jugadores con su perfil de juego estimado (interior, exterior o mixto), el mapa de tiros de cada jugador y sus quintetos. Los gráficos son interactivos (plotly).

La página **Previa** (una por rival, en `previas/`, y en el menú la del próximo) cruza lo que hace cada equipo con lo que permite el otro (`metrics/preview.py`): tres claves, dónde hacer daño, qué nos pueden hacer, a quién parar, a quién se parecen, su rotación, ideas y un pronóstico orientativo. En la página de cada partido, **la previa frente a lo que pasó** repite ese cálculo solo con las jornadas anteriores y dice si se cumplió.

La página **Comparativa** pone al Leioa frente a cualquier equipo de la liga (por defecto, el próximo rival; se cambia con un desplegable) con el acumulado de la temporada: ritmo, eficiencia, diferencia de puntos en cada cuarto, tiro, rebote, balón, origen de los puntos y lo que permite cada defensa, con la media de la liga y el puesto de cada equipo en cada cifra.

La página **Rankings** (`rankings.html`, enlazada desde el Resumen y desde Liga) dice en qué puesto está el Leioa en cada cifra de la temporada: puntos, tiros de 1, de 2 y de 3, rebotes, asistencias, pérdidas, faltas, origen de los puntos, eficiencia y lo que permite su defensa. Al tocar una cifra se abre la lista de todos los equipos con su total. El puesto sale de la media por partido, no del total, para que no pese haber jugado un partido más, y cada uno lleva su confianza (`metrics/rankings.py`).

Cada término técnico lleva un botón **?** con su explicación (se toca en el móvil o se pasa el ratón en el ordenador), y cada página incluye **conclusiones automáticas**: estilo de juego, fortalezas, puntos débiles, jugadores clave, ideas para el partido y claves de cada partido. Las conclusiones salen de reglas fijas con umbrales explícitos (`metrics/insights.py`), no de un modelo de lenguaje, así que cada frase se puede comprobar con los números de la página.

Hoja del cuerpo técnico (opcional, `staff.py`): posición, altura y disponibilidad de los jugadores en `data/plantilla.csv`. No se versiona porque el repositorio es público; en la publicación se escribe desde el secreto `PLANTILLA_CSV`. Solo guarda "disponible: sí/no", nunca el motivo.

Resumen redactado (opcional, `ai_report.py`): en la publicación, GitHub Models (gratuito, con el `GITHUB_TOKEN` del propio workflow y el permiso `models: read`) redacta la previa del próximo rival a partir de sus frases. Se comprueba automáticamente que cada número y cada jugador que cita están en esas frases; si no, no se publica.

Para generarla:

```bash
uv run python -m leioa_stats.web
```

Para verla en local, sírvela con:

```bash
uv run python -m http.server 8000 --directory site
```

Después abre <http://localhost:8000>.

## Temporadas pasadas y prueba retrospectiva

Las temporadas pasadas de la misma liga (1ª Mas-Liga Regular - Único) están en `HISTORY_GROUPS` de `history.py`: 2511 (2025-26) y 2138 (2024-25). Para descargarlas (la publicación lo hace sola):

```bash
uv run python -m leioa_stats.history
```

Para otra temporada, con el número de su grupo en basketbasko.com (`group/?id=<número>`):

```bash
uv run python -m leioa_stats.history <número del grupo>
```

Se guardan en `data/raw/history/<número>/`. Los jugadores se unen entre temporadas por el uuid del acta. Para comprobar si las conclusiones de las primeras jornadas se mantienen al final (y si los umbrales de confianza están bien puestos):

```bash
uv run python -m leioa_stats.backtest data/raw/history/<número> 4
```

Resultado con las dos temporadas pasadas (conclusiones de equipo que siguen del mismo lado de la media de la liga en la jornada 26):

| Corte | Confianza alta | Confianza media | Sin conclusión (no se muestran) |
|---|---|---|---|
| Jornada 4 | 27 de 30 (90 %) | 37 de 45 (82 %) | 72 % |
| Jornada 8 | 36 de 37 (97 %) | 40 de 43 (93 %) | 79 % |

Las de confianza alta aguantan casi siempre; las de confianza media de la jornada 4 fallan en 1 de cada 5. Lo que no se muestra se mantiene bastante menos.

## Publicación

GitHub Actions (`.github/workflows/publish.yml`) descarga los partidos nuevos, genera la web y la sube por FTP a la carpeta `web/leioa` del hosting en **cdmon**. La carpeta `web` es la raíz pública del dominio, así que la web queda en <https://ownbasketball.com/leioa/>. Se ejecuta a mano, cuando el usuario decide publicar: pestaña *Actions* > *Publicar web* > *Run workflow* (rama `main`), o con `gh workflow run publish.yml`. Además, de forma temporal, se lanza solo **cada lunes a las 10:00** (hora de Madrid) hasta la fecha de `PUBLISH_UNTIL` en el workflow (ahora el 14 de diciembre de 2026); después, la ejecución programada termina sin publicar. Para alargarla, cambia esa fecha; para quitarla del todo, borra el bloque `schedule` y el trabajo `check`.

La web no se indexa en buscadores (`noindex`): se ve con el enlace, pero no aparece en Google.

Configuración en GitHub (*Settings* > *Secrets and variables* > *Actions*):

| Tipo | Nombre | Valor actual |
|---|---|---|
| Secreto | `FTP_SERVER` | Servidor FTP que muestra el panel de cdmon, solo el nombre: sin `ftp://`, puerto ni carpeta |
| Secreto | `FTP_USERNAME` | Usuario FTP **secundario** de cdmon, limitado a `web/leioa`: al conectarse solo ve esa carpeta |
| Secreto | `FTP_PASSWORD` | Contraseña de ese usuario |
| Variable | `FTP_SERVER_DIR` | `./`: la ruta se cuenta desde donde entra el usuario FTP, y este entra directamente en `web/leioa`. Con el usuario principal, que entra en la raíz de la cuenta, sería `web/leioa/` |
| Variable | `FTP_PROTOCOL` | `ftp`: el servidor de cdmon no admite FTP cifrado (responde `500 AUTH not understood` a FTPS) |

Notas:

- **Nunca apuntes `FTP_SERVER_DIR` a `web/`.** La web corporativa del mismo hosting se publica con la misma herramienta y tiene su registro `web/.ftp-deploy-sync-state.json`: la subida lo tomaría como propio y borraría sus archivos.
- **Caché de los navegadores:** el hosting guarda en el navegador el CSS y los scripts 30 días y las páginas 1 hora. Para que nadie vea una mezcla de versiones tras publicar: cada página enlaza el CSS y los scripts con la huella de su contenido (`style.css?v=...`), así que una versión nueva tiene otra dirección; y el `.htaccess` que genera la web hace que las páginas se comprueben en cada visita (si no han cambiado, el servidor responde 304 sin mandarlas otra vez).
- **La subida solo toca lo suyo:** guarda su registro en `web/leioa/.ftp-deploy-sync-state.json`, sube solo las diferencias y solo borra archivos que subió ella.
- **Seguridad:** el FTP va sin cifrar, pero con un usuario que solo puede tocar `web/leioa`: si su contraseña se filtrara, la web corporativa y el resto del hosting quedan fuera de su alcance. Si el plan de cdmon ofrece SFTP, sería aún mejor (requiere otra acción de subida en el workflow).
- **Antes de cambiar el usuario FTP o `FTP_SERVER_DIR`,** conéctate con ese usuario en FileZilla y mira qué ve al entrar: si ve `index.html`, `equipos` y `partidos`, la carpeta es `./`.
- **Errores ya vistos:**
  - `ENOTFOUND`: `FTP_SERVER` mal escrito.
  - `500 AUTH not understood`: el servidor no admite FTPS (usar `FTP_PROTOCOL=ftp`).
  - La web responde 403 y la carpeta está vacía: `FTP_SERVER_DIR` no se cuenta desde donde entra el usuario FTP; los archivos acaban en otra carpeta.
  - `ECONNRESET`: corte puntual del servidor; volver a lanzar la publicación.

Sin esta configuración, el workflow genera la web igualmente (se puede descargar desde la ejecución, en *Artifacts*), pero no la sube. Es una web estática: se puede publicar en cualquier hosting que sirva HTML, sin necesidad de Python.

## Diario de visitas

La web es para el cuerpo técnico (cinco personas como mucho). Para saber si la usa solo el entrenador o más gente, cada página apunta sus visitas, sin cookies, sin guardar nada en el aparato y sin la IP:

- `static/visits.js` avisa al abrir una página (página, procedencia y pantalla), cada 30 segundos mientras la pestaña está visible (tiempo de lectura) y cuando una sección de la portada pasa por el centro de la pantalla. Al revisar la web en local no envía nada.
- `php/registrar.php` se ejecuta en el hosting: comprueba cada aviso y lo apunta, con la hora y el navegador, en `datos/visitas-AAAA-MM.php`, una línea por aviso.
- El archivo de datos empieza con un `exit` de PHP: si alguien lo pide desde internet, no ve nada. `datos/.htaccess` también bloquea la carpeta. La publicación no toca `datos/`.

El informe está en <https://ownbasketball.com/leioa/informe.php> y pide contraseña cada vez (sin cookies):

- La contraseña es el secreto de GitHub `INFORME_CLAVE`, que crea el usuario. Al publicar, se guarda solo su huella (*hash*) en `informe-clave.php`. Sin el secreto, el informe queda desactivado. Para cambiar la contraseña, se cambia el secreto y se vuelve a publicar.
- **Aparatos:** cada navegador con su pantalla, con visitas, tiempo y última visita. Se les puede poner nombre y marcar los propios como "soy yo" para que no cuenten. Los nombres se guardan en `datos/aparatos.php`, con la misma protección.
- **Visitas:** una a una. Mismo aparato y menos de 30 minutos entre páginas cuentan como una visita. El tiempo es el que las páginas estuvieron a la vista.
- **Límites:** la misma persona con móvil y ordenador cuenta como dos aparatos, y dos aparatos idénticos (mismo modelo, versión y navegador) se verían como uno.

### Aviso por Telegram

Cada visita nueva manda un mensaje por Telegram con el aparato (o su nombre del informe), la página, la hora y la procedencia:

- **Configuración:** el usuario crea un bot con `@BotFather` y guarda dos secretos de GitHub: `TELEGRAM_TOKEN` (el token del bot) y `TELEGRAM_CHAT_ID` (su chat con el bot, que se ve en `https://api.telegram.org/bot<token>/getUpdates` después de escribirle). Al publicar, se guardan en `telegram-config.php`, que desde internet no se puede leer. Sin los secretos, el aviso queda desactivado.
- **Cuándo avisa:** una vez por visita, con el mismo criterio que el informe (mismo aparato y menos de 30 minutos entre páginas). No avisa de los aparatos marcados como "soy yo". Como mucho manda 10 avisos por hora, por si alguien envía avisos falsos a `registrar.php`. El estado se guarda en `datos/telegram.php`.
- **Sin esperas:** `registrar.php` responde primero al navegador y luego escribe a Telegram, con 3 segundos como máximo. Si Telegram falla, la visita se apunta igual.
- **Comprobación:** el informe dice si el aviso está activado y cómo fue el último envío. Si falla, muestra el motivo (por ejemplo, que el hosting no deja conectarse a otras webs), sin el token.
- **Seguridad:** el token nunca está en el navegador ni en el repositorio, y tampoco en el artefacto de la publicación: se escribe después de guardarlo. Viaja al hosting por el FTP sin cifrar, igual que la contraseña FTP. Si se filtra, se cambia en `@BotFather` (`/revoke`) y en el secreto, y se vuelve a publicar.

## Estado

Proyecto en fase inicial: la descarga y la validación de partidos ya funcionan. En los dos primeros partidos no hay errores, solo dos avisos de anotación (un cambio no anotado y una falta técnica que no aparece en el jugada a jugada). Ya se calculan las métricas básicas, de tiro, avanzadas, de quintetos y el +/-. La web ya se genera en local, con scouting de los 14 equipos. El siguiente paso es publicarla y automatizar la actualización tras cada jornada.
