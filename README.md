# ARES — aplicación Django

## Instalación en pre-producción (servidor)

Requiere Python 3.10–3.14, Git y PostgreSQL 14 o superior. Los comandos están para **Linux**; en **Windows** se indica la diferencia.

**1. Crear el ambiente virtual**
```bash
mkdir ares && cd ares
python3 -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
```

**2. Descargar el código fuente**
```bash
git clone https://github.com/UTVAM-Software/2026-III-Ares.git
cd 2026-III-Ares
```

**3. Configurar la base de datos y el archivo `.env`**
```bash
sudo -u postgres psql -c "CREATE DATABASE ares_db;"     # Windows: psql -U postgres -c "CREATE DATABASE ares_db;"
python configurar_env.py
```
`configurar_env.py` pregunta los datos de PostgreSQL y los hosts permitidos (agregar la IP o el dominio del servidor) y crea `.env` con una clave secreta aleatoria. También se puede copiar `.env.example` a `.env` y completarlo a mano.

**4. Instalar las herramientas de la aplicación (Django)**
```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py setup_ares
python manage.py collectstatic --noinput
python manage.py createsuperuser
```
`migrate` crea las tablas y los cinco roles (Administrador, Operador, Observador, Solo lectura y Cliente). `setup_ares` vuelve a verificar los roles sin crear contraseñas.

**5. Activar el servicio web**
```bash
python manage.py runserver 0.0.0.0:8000
```
Abrir `http://IP_DEL_SERVIDOR:8000/` e iniciar sesión con el superusuario del paso 4.

Notas: con `DJANGO_DEBUG=0` la aplicación sirve sus estilos mediante WhiteNoise. `DJANGO_HTTPS=1` solo debe activarse cuando el servidor tenga HTTPS; con `0` funciona por HTTP. La conexión con el robot físico (Control WiFi) se integrará en una actualización posterior.

Servidor académico de misiones, roles, telemetría y trazabilidad. PostgreSQL es la base funcional. La integración física del robot no se considera acreditada por las pruebas del servidor.

## Instalación local en Windows

Requiere Python 3.10 o posterior y PostgreSQL. El entorno antiguo `../Ares` contiene una ruta de otra computadora; usar `.venv` dentro de este proyecto.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
# Completar .env con la conexión EXISTENTE y un secreto aleatorio.
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py setup_ares
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

No reemplazar un `.env` ya configurado. `setup_ares` no crea contraseñas conocidas ni restablece cuentas existentes. Crear un administrador nuevo, solo si es necesario, con `manage.py createsuperuser`; después vincularle un perfil ARES desde la aplicación. Un superusuario puede entrar a la administración sin perfil; necesita perfil para crear misiones.

## Producción: Vercel + Supabase

Vercel ejecuta Django (detecta `manage.py` y `WSGI_APPLICATION`; no requiere `vercel.json`) y publica `/static/` en su CDN tras ejecutar `collectstatic` automáticamente. Vercel no guarda datos ni archivos: la base de datos es PostgreSQL en Supabase. ARES no almacena archivos subidos, por lo que no necesita otro servicio de almacenamiento.

**1. Supabase.** Crear el proyecto en la región East US (North Virginia) y guardar la contraseña de la base fuera del repositorio. En *Integrations → Data API* desactivar *Enable Data API* (ARES se conecta directo por PostgreSQL y no la usa). En *Connect* copiar los datos del *Session pooler* (puerto 5432) y del *Transaction pooler* (puerto 6543).

**2. Crear tablas en Supabase desde una computadora** (Session pooler; variables solo en la sesión de PowerShell, no en archivos):
```powershell
$env:DB_HOST="aws-<n>-<region>.pooler.supabase.com"; $env:DB_PORT="5432"
$env:DB_NAME="postgres"; $env:DB_USER="postgres.<ref>"; $env:DB_SSLMODE="require"
$s = Read-Host "Contrasena de Supabase" -AsSecureString
$env:DB_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))
python manage.py migrate
python manage.py setup_ares
python manage.py createsuperuser
```
Cerrar la ventana al terminar. Las variables de entorno tienen prioridad sobre `.env`.

**3. Vercel.** *Add New → Project → Import* de este repositorio. Antes de desplegar, en *Environment Variables* (entorno Production):

| Variable | Valor |
|---|---|
| `DJANGO_SECRET_KEY` | nueva y distinta a la local: `python -c "import secrets; print(secrets.token_urlsafe(50))"` |
| `DJANGO_DEBUG` / `DJANGO_HTTPS` / `DJANGO_PROXY_HTTPS` | `0` / `1` / `1` |
| `DJANGO_ALLOWED_HOSTS` | `<proyecto>.vercel.app` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://<proyecto>.vercel.app` |
| `DB_NAME` / `DB_USER` / `DB_PASSWORD` | `postgres` / `postgres.<ref>` / contraseña de Supabase |
| `DB_HOST` / `DB_PORT` | host del Transaction pooler / `6543` |
| `DB_SSLMODE` / `DB_POOLER_TRANSACCION` | `require` / `1` |

Después de cambiar variables se debe volver a desplegar (*Deployments → ⋯ → Redeploy*). Cada merge a `main` publica una nueva versión.

Qué hace cada ajuste: `DB_SSLMODE=require` cifra la conexión con Supabase; `DB_POOLER_TRANSACCION=1` desactiva los cursores del servidor que el Transaction pooler no admite; `DJANGO_PROXY_HTTPS=1` hace que Django reconozca el HTTPS que atiende el proxy de Vercel (sin él, la redirección a HTTPS no termina). Activar `DJANGO_PROXY_HTTPS` solo detrás de un proxy que reescriba `X-Forwarded-Proto`.

El robot no se conecta a esta versión: consulta varias veces por segundo y agotaría el límite de invocaciones del plan gratuito de Vercel; además el firmware actual usa HTTP. Sigue operando con ARES ejecutándose en la red local.

## Demostración de la entrega 03-B

El robot todavía no está conectado. La batería de demostración y el plano son elementos visuales; la cámara muestra sin señal. No se presentan como mediciones reales. Login/logout, permisos y CRUD se evalúan con datos guardados en PostgreSQL y pueden demostrarse sin hardware. Las lecturas manuales se identifican como simuladas y validan el rango de su unidad.

Los listados permiten recorrer sus páginas conservando filtros. Misiones filtra por estado, nombre/zona y fecha de inicio; órdenes por misión, fecha de creación y acción. La pantalla distingue creador y operador responsable. Los botones respetan permisos y restricciones del registro; las vistas vuelven a comprobarlos ante peticiones directas.

Para evaluar CRUD usar registros de prueba editables: misión planificada sin evidencia, lectura simulada, evento manual, grupo y permiso personalizados. La bitácora automática y los registros históricos protegidos conservan las restricciones descritas abajo. La revisión/aprobación y fusión del PR siguen siendo requisitos de entrega.

## Política de acceso

- Un rol global: Administrador, Operador u Observador. El grupo global y el perfil deben coincidir; una configuración ambigua se deniega.
- Se comprueban permisos `view/add/change/delete` reales. Los permisos directos y grupos adicionales funcionan dentro de los límites del rol; no convierten a un observador en operador.
- Administrador: gestión global, con permisos y reglas de conservación. Operador y observador: únicamente misiones asignadas. Ser creador no sustituye la asignación.
- El operador responsable controla la misión; otro participante no puede editar sus órdenes o hallazgos.
- Una misión cerrada es de solo consulta, también para administración. El cambio de estado valida responsable activo y evita dos misiones en curso por robot, bloqueando filas en PostgreSQL.
- Cambiar el rol desde Cuentas o Perfiles sincroniza el grupo global. El vínculo con la cuenta es una relación uno a uno, no una búsqueda por correo.
- `/admin/` es consulta para superusuarios. Las operaciones se realizan desde la aplicación para aplicar las mismas reglas.

## CRUD y conservación

- Se completaron actualización de asignaciones y lecturas manuales y CRUD de permisos personalizados.
- Actividad es de solo consulta. Los eventos manuales se administran en `/telemetria/administracion/eventos/`; sus cambios generan eventos automáticos.
- La bitácora automática y las lecturas reales del dispositivo no se editan ni eliminan. Los eventos previos a la migración se conservan como protegidos porque su origen no puede inferirse de forma fiable.
- Los permisos nativos conservan su código y modelo; se puede modificar su nombre descriptivo. No se eliminan. Los permisos personalizados admiten CRUD completo.
- No se borran misiones con evidencia, sensores con lecturas ni perfiles/asignaciones que destruirían historial. Esas restricciones son decisiones de integridad; la rúbrica genérica de CRUD debe presentarse con esta justificación.
- `LoginThrottle` es almacenamiento interno de seguridad, no una entidad editable del negocio.

## Autenticación y configuración

Login por usuario o correo único, contraseñas validadas por Django y logout mediante POST con CSRF. Se bloquea durante una ventana de cinco minutos tras cinco fallos de identidad o veinte de IP. Los contadores son persistentes y no guardan identificadores en claro. Se usa la IP directa; no se confía en cabeceras de proxy suministradas por el cliente.

`.env` está excluido de Git. `DJANGO_DEBUG=1` permite desarrollo HTTP local. Para demostración HTTPS: `DJANGO_DEBUG=0`, un secreto largo, hosts y `DJANGO_CSRF_TRUSTED_ORIGINS` reales, certificado y terminación TLS correctamente configurados. Producción activa redirección HTTPS, cookies Secure/HttpOnly/SameSite, HSTS y protección de contenido. No habilitar confianza en un proxy sin controlar sus cabeceras.

El historial Git anterior puede contener secretos: retirar una clave del archivo actual no la borra de commits previos. La clave de sesión local se renovó; las sesiones anteriores deberán iniciar de nuevo. La contraseña PostgreSQL se conservó para mantener la conexión existente; rotarla requiere coordinar también la cuenta de PostgreSQL.

## Contrato de dispositivo

Las credenciales nuevas requieren al menos 24 caracteres y se guardan con hash. El formulario nunca muestra el token guardado. Guardar una credencial nueva la sustituye; desactivar el robot revoca sus peticiones. Usar HTTPS fuera del desarrollo local.

Todas las rutas son POST y exigen `Authorization: Bearer <credencial>`; no aceptan autenticación por cookies. La exención CSRF está limitada a estas rutas por dispositivo.

- `/telemetria/dispositivo/<codigo>/consultar/`: JSON `{}`; actualiza contacto y entrega como máximo una orden pendiente. Cada orden se entrega una sola vez. No se reenvía movimiento antiguo al reconectar.
- `/telemetria/dispositivo/<codigo>/confirmar/`: JSON con `id` UUID y `resultado` `aceptada` o `rechazada`. Solo se confirman órdenes enviadas, vigentes y del robot correspondiente.
- `/telemetria/dispositivo/<codigo>/lecturas/`: JSON con UUID `mision`, entero `sensor` y número finito `valor`. Valida pertenencia de sensor/robot y misión en curso; registra hora del servidor y origen real.

Cada orden limita duración a 1–2000 ms, acción conocida, secuencia positiva única por asignación y vencimiento de hasta 30 segundos; los botones del panel usan 500 ms y dos segundos de vigencia. Un envío pendiente no equivale a ejecución. Sin confirmación se muestra estado desconocido al vencer. Al perder enlace se bloquean movimientos; solicitar parada no afirma que el dispositivo la haya recibido.

El firmware debe implementar recepción/confirmación, autenticación, temporizador local <=2 s, rechazo de secuencias repetidas/vencidas y ausencia de reanudación automática. Esto no se sustituye con Django y aún necesita prueba física. El transporte implementado es HTTP de consulta; no se afirma cumplir WebSockets ni latencia de motores <50 ms. El video permanece como “sin señal” hasta integrar una cámara autorizada. Las lecturas introducidas por formulario se marcan simuladas.

## Pruebas

Sin tocar PostgreSQL:

```powershell
.\.venv\Scripts\python.exe manage.py test --settings=ares_project.test_settings
```

Con PostgreSQL, usando exclusivamente una base de prueba nueva:

```powershell
$env:ARES_TEST_DB='test_ares_isolated'
.\.venv\Scripts\python.exe manage.py test --settings=ares_project.pg_test_settings --noinput
```

Nunca usar el nombre de la base funcional en `ARES_TEST_DB`. El ejecutor crea y destruye la base de prueba. La suite cubre aislamiento por objeto, los tres roles, CRUD, contraseñas, limitación de acceso, CSRF, reglas de misión, dispositivo y todas las rutas HTML. `makemigrations --check --dry-run` verifica que el esquema coincide con los modelos.

## Migración y pendientes de evaluación

Las migraciones añaden campos sin eliminar registros: vinculan perfiles solo cuando el correo identifica una cuenta inequívoca y asignan responsable solo si hay exactamente un operador activo ya asignado. Los casos ambiguos quedan sin vincular y deben revisarse desde administración. La migración establece la matriz base de permisos de los tres grupos globales. Los tokens existentes se convierten a hash conservando la credencial de acceso; esto es irreversible, por lo que debe guardarse una copia de la base antes de migrar.

La validación del servidor no acredita la integración física, el rendimiento del robot, las cinco desconexiones, el video, una certificación OWASP/CWE ni una entrega en Classroom. PR revisado/aprobado, HTTPS real y evaluación de los RF/RNF restantes son pasos de entrega separados. No se publican cambios automáticamente.
