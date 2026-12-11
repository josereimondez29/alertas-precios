# Alertas de precios

Vigila fichas de producto, guarda cada medición en SQLite y avisa cuando el precio
hace algo que me interesa: cae, sube, llega a un objetivo, vuelve a haber stock o
marca un mínimo histórico. Está pensado para correr solo: una pasada desde cron o
un servicio systemd en una Raspberry.

No hay dependencias de scraping más allá de la biblioteca estándar. Los adaptadores
leen HTML, JSON y CSV; las reglas y los canales de aviso se configuran en un único
`config.json`. Todo se puede probar sin internet con las fixtures del repositorio.

## Probarlo en 3 comandos

```
make install
make demo
make test
```

`make demo` levanta un `http.server` local con las fixtures, siembra 30 días de
histórico y hace dos pasadas seguidas: la primera dispara las alertas, la segunda
demuestra que el cooldown no las repite. Al final imprime `datos/alerts.csv` y
apaga el servidor.

Salida real de la primera pasada (recortada):

```
Sembrados 120 precios históricos.

Cafetera XYZ 1.5L (cafetera-xyz)
  precio 89.90 EUR, antes 129.00, disponible: sí
  ALERTA alta caida_fuerte: cae 30.3% (129.00 -> 89.90)
  ALERTA media objetivo_cafetera: precio 89.90 <= objetivo 95.00
  ALERTA baja nuevo_minimo: nuevo mínimo: 89.90 (antes 129.00)

Monitor 27" QHD (monitor-27)
  precio 199.00 USD, antes 178.00, disponible: sí
  ALERTA media subida_fuerte: sube 11.8% (178.00 -> 199.00)

Mouse Inalámbrico (mouse-inalambrico)
  precio 24.00 USD, antes 25.00, disponible: sí
  ALERTA alta reposicion: vuelve a estar disponible a 24.00
  ALERTA baja nuevo_minimo: nuevo mínimo: 24.00 (antes 25.00)

Teclado Mecánico (teclado-mecanico)
  precio 44.90 USD, antes 54.00, disponible: sí
  ALERTA baja nuevo_minimo: nuevo mínimo: 44.90 (antes 54.00)

Resumen: 7 alertas nuevas, 0 en cooldown, 0 errores.
```

La segunda pasada, un segundo después:

```
Resumen: 0 alertas nuevas, 1 en cooldown, 0 errores.
```

Ese 1 es `objetivo_cafetera`, que sigue siendo cierto (89.90 <= 95.00) pero ya se
avisó hace menos de `cooldown_horas`. El resto de reglas se recalcula contra el
precio de hoy y deja de disparar.

## Qué automatiza

1. Descarga cada fuente configurada y la convierte en una `Oferta`
   (nombre, precio, moneda, disponibilidad, url).
2. Guarda la medición en la tabla `precios`, con marca de tiempo.
3. Evalúa las reglas contra el histórico (precio anterior y mínimo histórico).
4. Si una regla salta y no está en cooldown, escribe la alerta en la base y la
   manda por los canales activos: archivo siempre, Telegram y correo si hay
   variables de entorno.

## Arquitectura

```mermaid
flowchart LR
    C[cron / systemd] --> M[src/main.py]
    M -->|una vez o bucle con jitter| A[Adaptadores<br>html · json_api · csv]
    A --> M
    M --> D[(SQLite<br>productos · precios · alertas)]
    D --> R[Reglas<br>caída · subida · objetivo · stock · mínimo]
    R -->|alertas nuevas| N[Notificadores<br>archivo · telegram · correo]
    R -->|cooldown| X[se omiten]
```

| Ruta | Qué hace |
| --- | --- |
| `src/selectores.py` | Parser HTML propio y motor de selectores (`#id`, `.clase`, `[attr=valor]`, descendencia, `@json`). |
| `src/adaptadores/` | `html`, `json_api` y `csv`; todos exponen `obtener(url) -> list[Oferta]`. |
| `src/db.py` | Esquema SQLite, migraciones idempotentes y siembra del histórico. |
| `src/reglas.py` | Evaluación de reglas y construcción de alertas. |
| `src/notificar.py` | Archivo, Telegram y correo; degradación silenciosa a archivo. |
| `src/main.py` | CLI: `--una-vez`, `--cada`, `--seed`, `--dry-run`, `--sin-notificar`. |
| `fixtures/` | Ficha HTML, API JSON, ofertas CSV y 30 días de histórico. |
| `deploy/` | Unidad systemd y ejemplo de crontab. |

## config.json

```json
{
  "db": "datos/precios.db",
  "historial": "fixtures/historial.csv",
  "cooldown_horas": 12,
  "notificar": {"archivo": "datos", "telegram": false, "correo": false},
  "productos": [
    {
      "id": "cafetera-xyz",
      "nombre": "Cafetera XYZ 1.5L",
      "fuente": "html",
      "url": "https://tienda.example/cafetera",
      "selectores": {"nombre": "#nombre", "precio": "#producto .precio",
                     "moneda": ".moneda", "disponible": ".stock"}
    },
    {
      "id": "monitor-27",
      "nombre": "Monitor 27\" QHD",
      "fuente": "json_api",
      "url": "https://api.example/productos.json",
      "selectores": {"base": "productos[0]", "id": "sku", "nombre": "nombre",
                     "precio": "precio", "moneda": "moneda", "disponible": "disponible"}
    },
    {
      "id": "teclado-mecanico",
      "nombre": "Teclado Mecánico",
      "fuente": "csv",
      "url": "https://tienda.example/ofertas.csv",
      "selectores": {"id": "id", "nombre": "nombre", "precio": "precio",
                     "moneda": "moneda", "disponible": "disponible"}
    }
  ],
  "reglas": [
    {"nombre": "caida_fuerte", "tipo": "caida_pct", "umbral": 20, "severidad": "alta"}
  ]
}
```

Claves:

- `db`: ruta del archivo SQLite. Se crea con sus tablas al arrancar.
- `historial`: CSV que usa `--seed` para precargar precios (30 días en la demo).
- `cooldown_horas`: ventana en la que no se repite la misma regla para el mismo producto.
- `notificar`: carpeta del registro en archivo y banderas de Telegram/correo.
- `productos[].fuente`: `html`, `json_api` o `csv`.
- `productos[].url`: URL absoluta, o ruta relativa si se define `ALERTAS_BASE_URL`
  (la usa `make demo`) o si se ejecuta desde la raíz del repo.

En `json_api`, `base` selecciona el objeto o array del que cuelgan las demás rutas;
sin `base`, las rutas se resuelven desde la raíz del documento. Los índices van
entre corchetes: `productos[0].precio`. En `csv`, cada fila es una oferta y los
selectores son nombres de columna; el `id` de la fila manda sobre el `id` del
producto.

### Selectores HTML

- `tag`, `#id`, `.clase`, `tag[attr=valor]`, `tag#id.clase[attr=valor]`.
- Descendencia con espacios: `#producto .precio`.
- `@json` extrae JSON embebido: `script#datos@json ofertas[0].precio`.
- El texto se normaliza (espacios colapsados). Para precios entiende `89,90 €`,
  `1.299,00` y `199.00`.

## Reglas

Cada regla tiene `nombre` (aparece en la alerta), `tipo`, `severidad`
(`alta`/`media`/`baja`) y, opcionalmente, `producto` para limitarla a uno.

| Tipo | Dispara cuando | Campo |
| --- | --- | --- |
| `caida_pct` | el precio baja más de X% respecto a la última medición | `umbral` |
| `subida_pct` | el precio sube más de X% | `umbral` |
| `objetivo` | el precio es menor o igual al valor | `valor` |
| `vuelta_stock` | pasa de no disponible a disponible | — |
| `minimo_historico` | el precio queda por debajo del mínimo guardado | — |

Los umbrales son estrictos: justo en el 20% de caída no dispara, en 20.1% sí.
`objetivo` sí incluye el valor exacto. `minimo_historico` exige un mínimo nuevo,
no un empate.

## Notificaciones

El canal `archivo` siempre está activo: escribe `alerts.log` (una línea por alerta)
y `alerts.csv` (cabecera + filas, se añade sin reescribir) en la carpeta configurada.

Telegram:

```
export TELEGRAM_TOKEN=123456:ABC...
export TELEGRAM_CHAT_ID=123456789
```

y `"telegram": true` en `config.json`.

Correo:

```
export SMTP_HOST=smtp.example.com
export SMTP_PORT=587
export SMTP_USER=alertas@example.com
export SMTP_PASS=...
export ALERTA_EMAIL_TO=yo@example.com
export SMTP_FROM=alertas@example.com   # opcional
```

y `"correo": true`. Si falta configuración, el canal se omite con un aviso por
consola la primera vez y el registro en archivo sigue funcionando. Un fallo de red
al enviar tampoco tumba la pasada: se informa y se continúa.

## Uso diario

```
python -m src.main --una-vez              # una pasada, para cron
python -m src.main --cada 300             # bucle con jitter de ±10%
python -m src.main --una-vez --dry-run    # mide y muestra; no toca la base ni los archivos
python -m src.main --una-vez --seed       # precarga fixtures/historial.csv antes de medir
python -m src.main --una-vez --sin-notificar  # omite Telegram/correo; el archivo se escribe
```

Código de salida: `0` si todas las fuentes respondieron, `1` si alguna falló (las
demás se procesan igual), `2` si no se pudo leer la configuración.

`--dry-run` trabaja sobre una copia temporal de la base y descarta los cambios: sirve
para revisar selectores y reglas sin ensuciar el histórico.

## Despliegue

### systemd

```
sudo cp deploy/alertas-precios.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now alertas-precios
journalctl -u alertas-precios -f
```

La unidad asume usuario `pi` y el proyecto en `/home/pi/alertas-precios`; ajusta
`User`, `WorkingDirectory` y `ExecStart` si tu instalación es distinta. Usa
`--cada 300` y `Restart=always`. Las credenciales van en `.env`
(`EnvironmentFile`), no en la unidad.

### cron

```
*/15 * * * * cd /home/pi/alertas-precios && /usr/bin/python3 -m src.main --una-vez >> datos/cron.log 2>&1
```

Copia `deploy/crontab.example` con `crontab -e`. El cooldown evita que dos pasadas
seguidas repitan la misma alerta.

### Docker

```
docker build -t alertas-precios .
docker run --rm -v "$PWD/datos:/app/datos" alertas-precios
```

## Base de datos

Tres tablas, creadas con `CREATE TABLE IF NOT EXISTS` en cada arranque:

- `productos(id, nombre, url, moneda, fuente, creado_ts)`
- `precios(id, producto_id, precio, disponible, ts)` con índice por producto y fecha
- `alertas(id, producto_id, regla, severidad, mensaje, precio, ts)` con índice por
  producto, regla y fecha

El histórico crece con cada medición; para recortarlo, borra por fecha:

```
sqlite3 datos/precios.db "DELETE FROM precios WHERE ts < date('now','-1 year')"
```

## Pruebas

```
make test
```

22 tests con pytest, sin red: selectores (id, clase, atributo, anidado, `@json`),
rutas JSON con índices, los tres adaptadores contra las fixtures, cada regla con su
caso límite, cooldown, migración idempotente, CSV de alertas válido, aviso único de
canal sin configurar, `--dry-run` sin escrituras y una corrida completa que exige al
menos tres alertas.

## Limitaciones honestas

- Los selectores son frágiles: si la tienda cambia el HTML, hay que ajustarlos. No
  hay navegador ni JavaScript; solo se ve el HTML servido.
- Sin cabeceras de navegador reales ni rotación de proxies. Algunas tiendas
  bloquean clientes automatizados; respeta sus términos y su `robots.txt`.
- El adaptador CSV asume una fila por oferta y coma decimal o punto, no ambos
  formatos mezclados.
- `minimo_historico` compara contra todo el histórico guardado; si el producto
  cambia de variante o moneda, conviene empezar de cero con otra `id`.
- El cooldown es por producto y regla: una regla que sigue siendo cierta (por
  ejemplo `objetivo`) avisará una vez cada `cooldown_horas` mientras se cumpla.
- Telegram y correo se prueban en producción; los tests cubren la degradación a
  archivo, no el envío real.

## Autor

Jose Reimondez — GB Automations (Panamá)
