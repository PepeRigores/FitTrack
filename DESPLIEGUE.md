# Seguridad y publicación de FitTrack

## Configuración

- Usar un entorno virtual nuevo e instalar backend/requirements.txt. SECRET_KEY es obligatoria. Verificar que ya existe una clave privada estable antes de reiniciar Django. Si se utilizaba el valor público antiguo, programar su sustitución e invalidar sesiones y JWT. Nunca pasarla a Vite.
- Aplicar la migración 0005 tras el respaldo. Crea GoogleIdentity, protege el historial y añade Entrenadores con permisos de alta y edición. Revisar antes si existe un grupo homónimo. La migración se detendrá para evitar otorgar permisos a miembros anteriores.
- Con una cuenta superusuario activa y staff, ir a /admin/ → Usuarios, verificar la identidad del titular, seleccionar su cuenta y ejecutar Autorizar o Revocar como entrenador. No conceder staff. La API consulta permisos en cada petición. La interfaz actualiza el perfil al recuperar el foco o recargar. El catálogo conserva la lectura pública.
- Google es opcional. Configurar un cliente web de Google Identity Services con los orígenes JavaScript exactos, incluidos esquema y puerto de desarrollo y dominio HTTPS definitivo. Usar el mismo ID público en GOOGLE_CLIENT_ID del backend y VITE_GOOGLE_CLIENT_ID del frontend. Reiniciar Django y reconstruir Vite. Nunca incluir un secreto OAuth. Sin ID web se oculta el botón y sin ID backend el endpoint responde 503.
- Verificar que el servidor puede obtener los certificados de Google por HTTPS, especialmente con las restricciones de red del plan gratuito. Probar ambos formularios con una cuenta de prueba, repetir el acceso y comprobar que conserva el usuario. Confirmar rechazo de correo local coincidente (409) y acceso tradicional. No existe vinculación automática.
- Android podrá enviar un ID token destinado al cliente web en POST /api/auth/google/ como JSON con campo credential. La respuesta contiene access y refresh igual que el login local. GET /api/auth/me/ devuelve id, username y role. [Verificación de Google](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token).

## Auditoría y rotación antes de publicar

Hay dos claves Django distintas en el historial de settings.py. Una también estaba en la plantilla .env.example. Ambas se consideran públicas. La plantilla ahora exige completar SECRET_KEY en privado. No se ha inspeccionado el entorno de producción. El análisis por patrones no garantiza la ausencia de otras credenciales.

Desde backend, en una consola privada con las mismas variables, versión y entorno virtual que WSGI, ejecutar `python manage.py shell < check_public_keys.py`. Si WSGI define variables propias, cargar primero esa misma configuración sin imprimirla. El script compara internamente las claves efectivas con dos huellas públicas y muestra solo el resultado por uso. Un fallo de configuración requiere revisión y una ausencia de coincidencia no garantiza entropía ni confidencialidad. No imprimir variables, usar diffsettings ni pegar valores en tickets.

Con aprobación específica para producción, si hay coincidencia o se reutilizó una clave pública, detener el acceso, sustituir SECRET_KEY por un valor aleatorio privado exclusivo del servidor y retirar toda clave pública de SECRET_KEY_FALLBACKS. Simple JWT usa por defecto SECRET_KEY. Si se personalizó SIGNING_KEY y también está expuesta, rotarla por separado. Recargar todos los procesos, repetir la comprobación, verificar rechazo de JWT de acceso y renovación anteriores y exigir nuevo inicio de sesión. Invalidar sesiones y revisar actividad administrativa. Cambiar contraseñas reutilizadas de las cuentas de demostración y cualquier credencial de base de datos o proveedor que se confirme expuesta. No recuperar claves públicas durante un rollback. [Django](https://docs.djangoproject.com/en/5.2/ref/settings/#secret-key) y [Simple JWT](https://django-rest-framework-simplejwt.readthedocs.io/en/latest/settings.html#signing-key).

## CI y propuesta de despliegue sin gasto adicional

El cliente tiene reglas SPA en frontend/vercel.json y usa por defecto https://rigores.pythonanywhere.com/api/ en producción. En desarrollo revisar VITE_API_URL en .env.local para apuntar a http://127.0.0.1:8000/api/. No se han comprobado paneles, cuotas ni integraciones activas. No ejecutar backend/build.sh en producción porque genera migraciones durante el despliegue.

1. La retirada del índice conserva los archivos en este Mac y deja accesibles las versiones históricas. Antes de actualizar otros equipos o el servidor, respaldar por separado sus bases, configuración y archivos locales. Un git pull puede borrar artefactos anteriormente versionados. Recrear el entorno fuera del checkout y ejecutar python manage.py collectstatic --noinput en cada versión. Revisar el mapeo de /static/. Restringir CORS y orígenes de confianza, verificar DEBUG=False y ejecutar manage.py check --deploy.
2. .github/workflows/ci.yml ejecuta pruebas en PR hacia main y push a main. Usa runners Linux estándar para el [repositorio público](https://docs.github.com/en/billing/concepts/product-billing/github-actions), permisos de lectura, SQLite en memoria y un valor fijo exclusivamente de pruebas. No usa secretos ni publica. Tras subir el flujo, exigir backend y frontend como comprobaciones de rama. Si falla una prueba, bloquear el despliegue. Las fases siguientes son una propuesta pendiente de autorización.
3. Tras CI en main, serializar publicaciones. Para PythonAnywhere preparar un ZIP por SHA con solo código backend, migraciones y dependencias declaradas. Subirlo con la API de archivos y usar una consola dedicada para ejecutar un script fijo de despliegue que compruebe el SHA, prepare un entorno aislado y registre el resultado. Guardar el token de PythonAnywhere solo en secretos de producción. Confirmar primero disponibilidad de archivos, consola, recarga y espacio en el plan actual. Si falla alguna condición, mantener la ejecución manual desde consola sin contratar servicios. [API de PythonAnywhere](https://help.pythonanywhere.com/pages/API/).
4. Antes de migrar, detener escrituras y guardar fuera del repositorio una copia cifrada y restaurable de la base real mediante mysqldump --single-transaction para MySQL/InnoDB o .backup para SQLite. Probar la restauración aislada, revisar migrate --plan y aplicar migrate --noinput. Conservar código y entorno anteriores. Activar la nueva versión mediante la ruta WSGI estable, recargar y esperar GET /api/ejercicios/ 200 y /api/auth/me/ sin token 401.
5. Solo entonces promover el frontend del mismo SHA en Vercel con raíz frontend y VITE_API_URL de producción. Desactivar la promoción automática que eluda las pruebas, o usar una rama de producción actualizada tras validar la API. Comprobar /login y recarga directa de /ejercicios. [Git en Vercel](https://vercel.com/docs/git).
6. Si falla el frontend, volver al despliegue anterior de Vercel. Si falla el backend, detener escrituras y recuperar el entorno anterior solo si conserva las restricciones de seguridad. No reabrir la API vulnerable. La migración de grupo es irreversible y la tabla nueva puede contener identidades. Preferir corregir hacia adelante. Restaurar la copia solo ante daño o incompatibilidad y tras conciliar escrituras posteriores. Verificar los tres roles antes de reabrir.


## Contingencia de Google

Si falla el acceso, revisar el origen exacto, el ID web en ambos servicios, el reloj y la salida HTTPS a los certificados de Google. Ante un corte temporal mantener la base y el mismo sub. Desactivar el botón dejando VITE_GOOGLE_CLIENT_ID vacío y recompilando, y vaciar GOOGLE_CLIENT_ID y reiniciar la API si también hay que cerrar el endpoint. El acceso con contraseña permanece para cuentas locales. Las cuentas creadas solo con Google deberán esperar a que se recupere el proveedor o pasar por recuperación verificada. Nunca enlazar por coincidencia de correo.

## Actualización de autenticación por correo

Consultar [contrato y configuración de correo y Google](AUTENTICACION.md). Publicar API y web de manera coordinada. Los clientes antiguos que envían username dejarán de autenticar y los JWT anteriores sin marca de revocación requerirán una nueva sesión. No activar sin comprobar la entrega de correo.

1. Detener escrituras, respaldar y validar una restauración. Con el código nuevo ejecutar `python manage.py shell < check_emails.py` primero en una copia aislada. Solo lee las direcciones y muestra totales o IDs problemáticos. Resolver direcciones ausentes, inválidas o repetidas con los titulares antes de migrar. Nunca generar direcciones, borrar ni fusionar cuentas. No usar comandos de importación masiva que omitan la normalización.
2. Ensayar en el mismo motor y cotejamiento que producción. Revisar que MySQL admite un índice único de 254 caracteres y que no considera equivalentes direcciones distintas tras normalizar. En caso de conflicto detener la publicación y resolverlo antes de reintentar. Revisar migrate --plan. Las migraciones 0006 y 0007 crean las tablas de verificación y acciones, normalizan auth_user.email y añaden el índice único fittrack_email_unique. No cambian IDs, grupos, contraseñas ni entrenamientos. Conservar el respaldo porque la reversión no recupera mayúsculas ni espacios. Verificar el índice tras reconstrucciones futuras de auth_user.
3. Las cuentas Google vinculadas conservan su identidad. Para cuentas tradicionales anteriores, solicitar enlace de verificación desde login y confirmar con la contraseña existente. Si se perdió antes de verificar, requerir comprobación manual de titularidad. No dar por verificado un correo heredado. Probar login, perfil, permisos, recuperación, invalidación de JWT y conservación de registros. Si falla detener el alta, conservar los datos y corregir antes de reabrir.

## Desarrollo y entrega de favoritos

Arrancar Vite con `VITE_API_URL=http://127.0.0.1:18991/api/ npm run dev -- --host 127.0.0.1` desde frontend, indicando el puerto real de la instancia local. Vite en desarrollo y la web abierta en loopback bloquean una API ausente, inválida o externa. Para el emulador usar `FITTRACK_DEBUG_URL=http://10.0.2.2:18991/api/`. Reservar 18991 para pruebas con datos desechables.

El ensayo remoto anterior cubría hasta 0007. La migración 0008 crea la tabla vacía de favoritos. Antes de entregar, preparar un paquete nuevo, respaldar código, SQLite y configuración y ensayar en copia hasta 0008. Probar aislamiento con dos cuentas y ambos clientes. Activar primero la API en la ventana coordinada con la web y después distribuir Android. La app móvil necesita GET /api/favoritos/ al cargar. No revertir 0008 con favoritos escritos sin exportarlos y comprobar la restauración. Volver a los clientes compatibles si se revierte la API.

## Evaluación de PostgreSQL y VPS

Recomendación para el uso actual: mantener SQLite y la infraestructura existente mientras sean suficientes la concurrencia y las copias. Un VPS añade actualizaciones de seguridad, TLS, monitorización, copias externas y recuperación. No se presupone que sea gratuito. Evaluar el cambio ante bloqueos de escritura o necesidades operativas concretas. La web y Android mantendrían el contrato HTTPS. Nunca exponer el puerto de PostgreSQL a los clientes.

1. Django 5.2 admite [PostgreSQL 14 o posterior](https://docs.djangoproject.com/en/5.2/ref/databases/#postgresql-notes). La configuración ya interpreta DATABASE_URL mediante dj-database-url, pero falta fijar una versión compatible de psycopg 3. En un futuro ensayo usar una instancia privada desechable con conexión TLS verificada o socket local, cuenta de migración y permisos mínimos de ejecución. La utilidad de ensayo SQLite no valida este motor.
2. Antes de importar, añadir una migración nueva específica de PostgreSQL para garantizar unicidad sobre lower(trim(email)) en auth_user. La 0007 usa email simple fuera de SQLite. Auditar primero correos vacíos, colisiones, Unicode y diferencias de intercalación. Detenerse ante conflictos. Probar también altas simultáneas, relaciones protegidas, fechas UTC, estadísticas por día y favoritos en CI con PostgreSQL efímero además de SQLite.
3. Ensayar desde una copia SQLite consistente y privada. Aplicar migraciones de la versión elegida en la copia y en un destino vacío. Transferir por ORM en transacción conservando IDs, hashes de contraseña, estados de cuenta, identidades Google, correos verificados, ejercicios, sesiones de entrenamiento, registros y favoritos. Resolver grupos por nombre y permisos por clave natural, conciliando Entrenadores creado por migraciones. Regenerar content types y permisos, mapear referencias de auditoría y no importar sesiones web ni acciones temporales de correo. Proteger y eliminar los volcados transitorios después de verificar.
4. Ajustar secuencias con [sqlsequencereset](https://docs.djangoproject.com/en/5.2/ref/django-admin/#sqlsequencereset) para auth, api y demás tablas importadas. Comparar recuentos y resúmenes por ID y propietario, claves foráneas, roles y totales. Probar escritura con nuevos IDs, login y sincronización cruzada. Restaurar una copia de PostgreSQL como prueba de recuperación.
5. Solo tras aprobación, congelar escrituras, repetir el respaldo y la transferencia final, cambiar la conexión privada y verificar antes de reabrir. Si falla, volver al código, conexión y SQLite intactos antes de aceptar escrituras. Si ya hay escrituras nuevas, congelar de nuevo y reconciliar diferencias antes de volver. En VPS preparar también proxy TLS, proceso WSGI supervisado, cortafuegos, estáticos, copias cifradas fuera del host y alertas antes de decidir DNS.

## Ensayo privado de la versión 0008 con correo simulado

El ZIP mínimo para ensayo contiene código Django, migraciones, requisitos y rehearse.py. Los comprobadores independientes check_emails.py y check_public_keys.py se conservan en el checkout. El ensayo ejecuta la auditoría de correo de 0007 en la copia. No apuntar WSGI a este directorio.

1. Con autorización de transferencia, comparar SHA-256 con el comunicado antes de extraer en un directorio privado vacío, fuera de static y del sitio activo. Usar umask 077. Mantener intacto el respaldo anterior. Obtener otro respaldo SQLite consistente y reciente en fittrack-backups con nombre db.sqlite3. Usar una copia cerrada sin cambios WAL pendientes.
2. En el directorio extraído, usar Python 3.10 con dependencias aisladas, sin .env, variables de producción ni optimización. Ejecutar `python rehearse.py /ruta/fittrack-backups/FECHA/db.sqlite3`. Solo migra una copia temporal. Verificar integridad, relaciones, contenidos, elegibilidad de las cuentas, índice de correo y reversión 0008 → 0007 → 0008. El ensayo se detiene si existen favoritos para evitar una reversión con datos. Los totales de elegibilidad no prueban contraseñas ni acceso al buzón.
3. Detener el cambio ante cualquier discrepancia, contraseña incompatible o correo inaccesible. Verificar con permiso entrega, reenvío, recuperación, login anterior y Google en entorno aislado antes de sustituir versiones. Confirmar que los cuatro titulares puedan verificar su correo. No marcar correos como verificados manualmente.
4. Conservar versiones previas de API, WSGI, entorno y frontend. Antes de habilitar escrituras, si falla el cambio, restaurar conjuntamente versiones y copia SQLite comprobada con procesos detenidos. Después de habilitarlas conservar también la base nueva y reconciliar registros antes de restaurar. No revertir 0007 para intentar recuperar los correos originales.

## Sugerencias públicas de ejercicios

Aplicar el incremento privado de contacto solo a una copia extraída de fittrack-0008-resend.zip verificada por SHA-256. Conservar la versión anterior. El incremento añade api/contact.py y sustituye api/urls.py. Se reutiliza api/resend_backend.py sin cambios y no hay migraciones. Ejecutar manage.py check en aislamiento. El código web cambia en frontend/src/pages/LandingPage.tsx y frontend/src/services/api.ts. Compilar la web con el origen de API correcto y activar después del backend.

Configurar CONTACT_RECIPIENT solo en el entorno privado de Django con una dirección única del responsable, confirmada por el titular. Sin destinatario el endpoint devuelve 503. En producción exigir EMAIL_MODE=resend y DEFAULT_FROM_EMAIL con una dirección de fitnessmail.joseconesa.com. Esperar verificación del dominio en Resend, comprobar cuota y autorizar una prueba al buzón propio antes de abrir. No hay respuesta automática ni Reply-To al visitante. Para pruebas locales, DEBUG=True, EMAIL_MODE=locmem y CONTACT_RECIPIENT=owner@example.org. La interfaz distingue la simulación. Ejecutar python manage.py test api.test_contact sin credenciales reales.

POST /api/contacto/ recibe JSON de hasta 8192 bytes. message es obligatorio (5 a 1200 caracteres), name y email opcionales (80 y 254). website es una trampa que debe quedar vacía. Campos adicionales producen 400. El correo del visitante figura como texto sin verificar. Un 202 indica aceptación, sin garantía de entrega. La aplicación no guarda los mensajes en SQLite. El buzón y el proveedor sí procesan su contenido. Evitar registrar cuerpos y revisar información de privacidad y retención antes de publicar.

Se admiten hasta 4 intentos por IP en 10 minutos y 10 intentos de contacto por ventana móvil de 24 horas para reservar capacidad al correo de autenticación. El límite por IP usa caché por proceso y se reinicia con él. El presupuesto diario se comparte mediante archivos privados. Comprobar que REMOTE_ADDR representa al cliente en PythonAnywhere, sin fiarse de cabeceras reenviadas arbitrarias. Si es compartida o hay varios procesos, revisar el proxy y los límites antes de abrir. Para suspender el formulario, retirar CONTACT_RECIPIENT y recargar. Para revertir, restaurar la web y el paquete base sin tocar la base ni desactivar el correo de las cuentas.

## Entrega coordinada 0008 · lista para revisión

Estas instrucciones sustituyen las de activación parcial. La base activa está en 0004. El ensayo previo en copia llegó a 0008 con 4 usuarios, 20 ejercicios, 5 entrenamientos y 10 registros. No confundir el ensayo con un cambio en producción.

### Preparar sin activar

1. Usar únicamente fittrack-0008-resend.zip y fittrack-0008-contact-budget.zip. El segundo sustituye los incrementos contact y mail-budget. Contiene api/contact.py, api/urls.py, api/resend_backend.py, api/mail_budget.py y los dos módulos de pruebas test_contact y test_resend. No aplicar los incrementos anteriores. Desde la carpeta privada que contiene ambos ZIP, con el entorno de ensayo Python 3.10 y sus dependencias activados, ejecutar en Bash lo siguiente. La primera extracción crea una copia limpia de release-0008 sin tocar la existente.

```bash
(
set -eu
umask 077
sha256sum -c - <<'HASH'
fc278e144731ed2417b9f35cfd8ca7da1c9f5b63ea4b635ce3924a3dde59fc18  fittrack-0008-resend.zip
c6ac4991f7136b4f1533fcdfcb03dce32b9ffe559892f4624d7d8cd753e3715b  fittrack-0008-contact-budget.zip
HASH
trial=$(mktemp -d "$HOME/fittrack-trial.XXXXXXXX")
unzip -q fittrack-0008-resend.zip -d "$trial"
unzip -qo fittrack-0008-contact-budget.zip -d "$trial"
cd "$trial"
test ! -e .env
printf 'Copia privada %s\n' "$trial"
py=$(command -v python)
env -i PATH="$PATH" HOME="$HOME" PYTHONDONTWRITEBYTECODE=1 DEBUG=False \
  DATABASE_URL='sqlite://:memory:' EMAIL_MODE=locmem GOOGLE_CLIENT_ID='' \
  SECRET_KEY="$("$py" -c 'import secrets; print(secrets.token_urlsafe(64))')" \
  "$py" manage.py test api.test_contact api.test_resend --noinput
)
```

Resultado esperado de 10 pruebas correctas. Los errores HTTP simulados son intencionados. El ensayo usa SQLite en memoria, una clave efímera, Google desactivado, correo en memoria, solicitudes HTTPS simuladas y contadores temporales. No cargar variables WSGI ni credenciales reales. Si las dependencias están en una carpeta privada llamada dependencies junto a los ZIP, añadir PYTHONPATH="$ruta_absoluta_dependencies" al comando env con su ruta absoluta definida previamente. Producción requiere el entorno persistente descrito debajo. No apuntar WSGI a esta copia.

2. Sin cambios de esquema adicionales. Usar Python 3.10 y un entorno separado con requirements.txt. No instalar sobre el entorno activo. Crear con permisos 0700 un directorio persistente para cuotas fuera de las versiones. Verificar bloqueo POSIX entre procesos y reemplazo atómico en el host antes de activar. Conservar los ficheros al actualizar. No contienen direcciones ni mensajes.
3. Para probar en el Mac cargar con source el archivo privado Development/FitTrack-releases/google-local-test.env desde su ruta absoluta. Usar solo con SQLite temporal, clave efímera, DEBUG=True y secretos de producción ausentes. Arrancar Django en 127.0.0.1:18995 y Vite en 127.0.0.1:18996 con --strictPort. Si se autoriza Google real en local, añadir como origen JavaScript http://127.0.0.1:18996. Si se abre con localhost en su lugar, registrar http://localhost:18996 y ajustar FRONTEND_URL. No registrar la API ni 10.0.2.2 como origen de la web. El test instrumental aislado usa el puerto 18991 y los argumentos isolated=yes y audience igual al ID web.
4. En el servidor, sin cargar el entorno vivo, ejecutar rehearse.py con un respaldo privado reciente como se indica arriba. Confirmar recuentos, relaciones, contraseñas preservadas, índice, 0008 y reversión en copia. Comprobar el sistema y dependencias. Confirmar restricciones de host, proxy, origen, TLS, CORS, estáticos y límites de cuota antes de abrir.

### Variables de producción

ID web público común para GOOGLE_CLIENT_ID, VITE_GOOGLE_CLIENT_ID y FITTRACK_RELEASE_GOOGLE_ID:

`<ID público del cliente OAuth web>`

En Django mantener SECRET_KEY y RESEND_API_KEY exclusivamente en su configuración privada, sin copiarlas ni imprimirlas. Variables adicionales para la activación coordinada:

```dotenv
DEBUG=False
DATABASE_URL=sqlite:////home/<usuario>/FitTrack/backend/db.sqlite3
FRONTEND_URL=https://fitness.joseconesa.com
EMAIL_MODE=resend
DEFAULT_FROM_EMAIL=no-reply@fitnessmail.joseconesa.com
CONTACT_RECIPIENT=<buzón autorizado>
FITTRACK_MAIL_DIR=/home/<usuario>/fittrack-mail-budget
FITTRACK_AUTH_RECIPIENTS=<buzón autorizado>
```

No usar la ruta de la base activa para ensayos. En el piloto, FITTRACK_AUTH_RECIPIENTS solo permite correo de autenticación a buzones aprobados, separados por coma. Vacío bloquea esos envíos. El asterisco permite todos, reservarlo para una decisión explícita después de resolver direcciones ficticias y revisar abuso. Este filtro limita la entrega, no restringe el acceso al formulario de registro ni evita altas pendientes. Verificar el control del buzón del piloto antes de enviar. No confundirlo con el destinatario fijo del contacto. Sin Reply-To del visitante ni acuse automático. Origin, si llega, debe coincidir con FRONTEND_URL. Los clientes sin Origin siguen limitados por IP y cuota. Las reservas cuentan incluso ante fallos. Máximo 10 sugerencias y 70 correos de autenticación en 24 horas, margen de 20 sobre 100 para el resto del proyecto. Comprobar consumo externo y mensual en Resend. No es un límite global del proveedor.

Vercel, raíz frontend, npm ci y npm run build, salida dist, VITE_API_URL=https://rigores.pythonanywhere.com/api/ y VITE_GOOGLE_CLIENT_ID anterior. Preparar sin promover hasta validar la API. La URL pública autorizada es el origen exacto de FRONTEND_URL. Comprobar /privacidad y /privacidad?lang=en en el dominio canónico. Para Android usar FITTRACK_RELEASE_URL=https://rigores.pythonanywhere.com/api/ y FITTRACK_RELEASE_GOOGLE_ID anterior. El cliente de depuración no cubre la firma de distribución. Registrar paquete release y SHA-1 correctos y completar la marca Google antes de abrir a todos.

### Ventana de cambio y reversión

1. Con aprobación, detener escrituras y guardar un respaldo SQLite online consistente, código, entorno, configuración WSGI /var/www/<usuario>_pythonanywhere_com_wsgi.py y versión de Vercel. Validar integridad y conservar el respaldo previo. Repetir ensayo sobre la copia final. Revisar migrate --plan.
2. En mantenimiento, apuntar la nueva versión a la SQLite habitual y ejecutar python manage.py migrate --noinput, check --deploy y collectstatic --noinput. Revisar avisos. Cambiar ruta y entorno de WSGI, recargar, comprobar versión de esquema y recuentos. Promover la web coordinadamente. Los clientes anteriores usan otro contrato.
3. Ninguna migración envía mensajes. Para las cuatro cuentas académicas comprobar individualmente con el titular si el buzón existe y está bajo su control. No solicitar reenvíos en bloque ni probar direcciones ficticias. Si no son válidas, conservar los datos y resolver titularidad y corrección individual antes de habilitar su acceso. Para una dirección confirmada y aprobada, solicitar enlace en /verify, abrirlo e introducir la contraseña original. Comprobar login, perfil e historial. Sin contraseña y correo verificado, revisar manualmente. No fusionar ni marcar correos verificados por SQL.
4. Antes de reabrir, probar con autorización entrega y enlace real, recuperación, Google con usuario de prueba, privacidad, contacto, favoritos y aislamiento. No liberar Android hasta validar el mismo contrato. Si falla, mantener mantenimiento, restaurar en conjunto el WSGI y entorno anteriores, la base consistente con procesos detenidos y la versión Vercel anterior. Tras nuevas escrituras conservar también la base nueva y reconciliar diferencias antes de restaurar. No borrar los contadores de cuota.

## Acceso piloto

La web mantiene cerrado el registro y el formulario de contacto por defecto. Solo VITE_PUBLIC_ACCESS=true al compilar los abre. VITE_PRIVACY_EMAIL es opcional y se publica en la web si se configura. Usar únicamente una dirección aprobada para difusión pública. Revisar el aviso antes de la apertura.

Esta bandera solo controla la interfaz. Durante el piloto dejar CONTACT_RECIPIENT vacío para desactivar el contacto en Django y limitar FITTRACK_AUTH_RECIPIENTS al buzón autorizado. La lista limita envíos, no impide crear cuentas pendientes en la API. Conservar Google en modo de pruebas y restringir el acceso en el servidor si se necesita un piloto cerrado.

## Publicación del aviso de privacidad

Publicar desde main en Vercel con el proyecto frontend y el dominio canónico https://fitness.joseconesa.com. Mantener VITE_PUBLIC_ACCESS sin definir o en false. Este despliegue no abre registros ni requiere tocar Django. Verificar HTTPS y recarga directa de /privacidad y /privacidad?lang=en, el enlace al titular, AEPD y la redirección de /register a /login. Ante incidencias restaurar la versión anterior de Vercel.

Mantener FRONTEND_URL en el dominio canónico para enlaces de correo. Los orígenes autorizados en el servidor son el canónico y https://fitness-tracker-khaki-eight.vercel.app. El contacto comprueba el origen canónico. Comprobar ese origen también en Google. Conservar datos de cuenta y actividad mientras exista la cuenta. Verificar titularidad antes del borrado manual, revisar solicitudes pendientes tras una restauración y limitar los respaldos a recuperación.

## Apertura pública posterior al piloto (operación independiente)

Este bloque sustituye las instrucciones de activación del piloto para la apertura. Las variables del servidor ya están implementadas. No requiere cambios de esquema, datos ni roles.

### Antes de abrir

- El titular debe revisar el aviso en /privacidad y /privacidad?lang=en, confirmar identidad, buzón, finalidades y bases jurídicas, tratamiento de posibles datos de salud en notas o registros, proveedores, transferencias internacionales y tecnologías de terceros. Revisar procedencia y tratamiento de direcciones académicas de prueba antes de permitir reenvíos a cualquier dirección. No enviar invitaciones masivas.
- Determinar y comunicar criterios o plazos de conservación de cuentas pendientes, cuentas inactivas, registros de entrenamiento, mensajes, logs y respaldos. La expiración de enlaces no elimina cuentas. Acordar tratamiento de restauraciones y borrado en proveedores.
- Confirmar derechos aplicables, identificación del solicitante, tramitación de acceso, rectificación, borrado, limitación, oposición y portabilidad, retirada de consentimiento cuando corresponda, recurso ante la autoridad competente y plazos aplicables. La gestión es manual. Esta revisión técnica no certifica cumplimiento.
- Verificar que Google admite usuarios externos en producción, con marca, dominios, política y origen https://fitness.joseconesa.com aprobados según corresponda. Conservar solo identidad básica. Confirmar que el correo del titular coincide con el contacto ya publicado. Guardar configuración anterior y versión Vercel para revertir.

### Activación coordinada

1. Preparar la compilación pública de Vercel sin promoverla. Usar VITE_PUBLIC_ACCESS=true, VITE_API_URL=https://rigores.pythonanywhere.com/api/ y conservar VITE_GOOGLE_CLIENT_ID igual a GOOGLE_CLIENT_ID de Django. VITE_PRIVACY_EMAIL puede quedar sin definir para usar el buzón publicado en la landing. La bandera también muestra el formulario de sugerencias.
2. En PythonAnywhere quitar FITTRACK_PILOT_EMAIL de todas las fuentes, incluida WSGI y cualquier archivo de entorno. Un valor vacío bloquea todas las direcciones. Configurar FITTRACK_AUTH_RECIPIENTS con el carácter literal * y CONTACT_RECIPIENT con el buzón fijo aprobado. Mantener EMAIL_MODE=resend, DEFAULT_FROM_EMAIL=no-reply@fitnessmail.joseconesa.com, FRONTEND_URL=https://fitness.joseconesa.com, DEBUG=False, FITTRACK_MAIL_DIR persistente, claves y base existentes. Recargar trabajadores. Desde ese momento la API pública acepta altas.
3. Promover la web y verificar con destinatarios autorizados registro, confirmación, acceso por contraseña y Google, recuperación, contactos y perfil. GET /api/auth/me/ debe devolver usuario para cuentas nuevas y admin solo para el superusuario existente. Los grupos y privilegios se administran en Django. Google identifica por sub. Para correo coincidente sin vínculo se devuelve 409 y se requiere sesión local verificada, contraseña y consentimiento en Estadísticas.

### Límites y reversión

Autenticación anónima comparte 30 solicitudes por minuto por IP. Login admite 12 intentos por correo en 5 minutos, las solicitudes de correo 5 por dirección en 15 minutos y contacto 4 por IP en 10 minutos. La vinculación Google limita a 5 por minuto. Confirmar la IP de origen tras el proxy y considerar que el caché local se reinicia y puede variar entre procesos. Hay 70 reservas de autenticación y 10 de contacto por 24 horas móviles, incluidos intentos fallidos. Otros consumidores del proveedor quedan fuera de esos límites. Vigilar la cuota mensual y los errores de entrega. El 202 genérico no prueba entrega y un abuso distribuido puede agotar el cupo o dejar altas pendientes.

Para cerrar nuevas altas y correo a terceros, restaurar FITTRACK_PILOT_EMAIL y FITTRACK_AUTH_RECIPIENTS al buzón autorizado y vaciar CONTACT_RECIPIENT. Recargar y volver a la versión privada de Vercel o recompilar con VITE_PUBLIC_ACCESS=false. Revisar el estado anterior de Google. Esto no invalida JWT, enlaces ya emitidos ni el login tradicional de cuentas ya verificadas. No restaurar una base antigua ni eliminar altas para revertir este cambio de configuración.

## Medios de ejercicios (ImageKit)

Los archivos históricos siguen en `frontend/public/exercises/`. Los nuevos se guardan en ImageKit, en `/fittrack/exercises`; el modelo Ejercicio conserva únicamente las referencias. No hay migración de base de datos. El formulario envía `multipart/form-data` a la API de ejercicios, que valida el rol y contenido del archivo antes de subirlo. La clave nunca se envía al navegador.

Variables privadas del backend: `IMAGEKIT_PRIVATE_KEY` (clave restringida a gestión de medios de la cuenta dedicada) y `IMAGEKIT_URL_ENDPOINT` (URL `https://ik.imagekit.io/<id>`). Si faltan, se mantiene la edición tradicional por nombre de archivo sin mostrar el selector de subida. Límites de aplicación: 2 MiB por imagen JPG/PNG/WebP y 5 MiB por MP4; objetivo recomendado para vídeos cortos: menos de 1 MiB. No se eliminan automáticamente medios antiguos al reemplazarlos; conservar los originales fuera del servicio y revisar el almacenamiento utilizado.

La cuadrícula muestra 24 ejercicios por página y carga los vídeos al entrar en el área visible. El catálogo y la selección en entrenamientos mantienen la búsqueda y favoritos. Las pruebas de Django simulan ImageKit (sin usar claves o cuotas reales). La puesta en producción debe comprobar con un archivo de prueba autorizado que la URL devuelta se reproduce.

### Catálogo GymPlan CC0 (v2.2.0)
Fuente: https://github.com/namnq/workout-free-videos/tree/v2.2.0. Los 143 vídeos son animaciones de referencia generadas con IA, sin audio. El manifiesto de metadatos localizado, checksums y licencia CC0 se conservan en backend/api/catalog. Los archivos MP4 no se guardan en Git: el comando los descarga de la versión fijada, comprueba los hashes y el tamaño y los guarda en ImageKit con nombre determinista; no sobrescribe archivos. Los ejercicios coincidentes conservan su ID y relaciones; nuevas ejecuciones omiten las claves ya importadas.
- Antes de activar la migración 0009: respaldo SQLite de producción. Ejecutar `manage.py migrate` con configuración de la versión nueva.
- `manage.py import_gymplan`: plan sin escritura.
- `manage.py import_gymplan --apply --limit 1`: primera subida.
- `manage.py import_gymplan --apply`: resto de ejercicios, reanudable.
- Tras la importación, `manage.py classify_legacy` propone metadatos vacíos para ejercicios antiguos sin equivalente exacto; `--apply` los completa sin cambiar su vídeo, imagen, ID ni relaciones.

### Series individuales y descanso
Migración 0010: tabla SerieEjercicio relacionada con RegistroEjercicio. Ejecutar `manage.py migrate` con respaldo de la base de producción antes de activar la release. La API GET conserva los campos anteriores y devuelve `detalle_series` con número, cantidad, peso y descanso. POST/PATCH acepta `detalle_series` ordenado, sin exigir los campos antiguos. Los registros históricos se expanden al leerlos; un cliente antiguo no puede aplanar un registro de series diferentes. El temporizador web usa una fecha límite y se resincroniza al volver a la pestaña; no necesita servicios externos.
