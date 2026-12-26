# Una cuenta para web y Android

La API de Fitness Tracker conserva el identificador numérico de Django. Usar `id` como clave de perfil y la dirección de correo para entrar. El nombre de usuario sigue siendo interno y se conserva en cuentas antiguas. Los grupos de Django siguen determinando los permisos. El administrador de Django mantiene su entrada de personal separada.

## Contrato REST

Base `/api/auth/`. Enviar JSON por HTTPS con barra final. Las operaciones son POST salvo `me/`. Las dos últimas operaciones de perfil y vinculación requieren `Authorization: Bearer <access>`. Los campos de rol enviados en el alta se ignoran.

| Ruta | JSON de entrada | Éxito |
| --- | --- | --- |
| `register/` | `{"email":"demo@example.com","password":"…"}` | 202 con `detail` genérico. Sin JWT |
| `verify/resend/` | `{"email":"demo@example.com"}` | 202, mismo mensaje |
| `verify/` | `{"token":"…","password":"…"}` | 204. Introducir la contraseña actual para confirmar el buzón y evitar activar una cuenta creada por otro |
| `login/` | `{"email":"demo@example.com","password":"…"}` | 200 con `access` y `refresh` |
| `refresh/` | `{"refresh":"…"}` | 200 con `access`. Conservar el refresh vigente |
| `reset/` | `{"email":"demo@example.com"}` | 202, mismo mensaje. Solo envía a cuentas activas con correo verificado y contraseña local |
| `reset/confirm/` | `{"token":"…","password":"…"}` | 204. La contraseña nueva invalida los JWT anteriores |
| `google/` | `{"credential":"…"}` | 200 con el mismo par JWT local. Se admite exclusivamente el ID token |
| `google/link/` | `{"credential":"…","password":"…","consent":true}` | 204. Requiere sesión, contraseña actual y mismo correo verificado en ambos lados |
| `me/` GET | sin cuerpo | 200 con `id`, `username`, `email`, `role` y `google_linked`. Roles `usuario`, `entrenador`, `admin` |

El correo se recorta y se pasa a minúsculas, sin eliminar puntos ni sufijos. La contraseña conserva espacios y admite hasta 256 caracteres. En altas y cambios se aplican los validadores Django (mínimo 8, similitud, contraseñas comunes y totalmente numéricas). Una solicitud válida de alta, reenvío o recuperación recibe la misma respuesta incluso si no se manda correo. El duplicado conserva contraseña, permisos y usuario. Si una cuenta pendiente no reconoce la contraseña de registro, resolver la titularidad por soporte antes de habilitarla.

- 400 para campos inválidos o `code=invalid_or_expired` en confirmaciones fallidas. 401 para credenciales o JWT inválidos. 403 con `code=verification_required` tras contraseña correcta pendiente de verificar. Ofrecer el reenvío. 403 también para vinculación no autorizada o cuenta Google desactivada.
- 409 si el correo de Google pertenece a otra cuenta o la identidad ya está vinculada. Entrar por el método original y vincular voluntariamente en Estadísticas. Nunca unir cuentas por correo. 503 si falta el cliente de Google o no se pueden consultar certificados.
- 429 con Retry-After. Límite por IP de 30 solicitudes públicas de cuenta por minuto, salvo refresh. Por dirección se permiten 5 peticiones de correo en 15 minutos y 12 intentos de login en 5 minutos. Máximo 5 vinculaciones por usuario por minuto. En varios procesos configurar caché compartida y revisar la IP efectiva del proxy antes de habilitar tráfico público. Actualmente se usa REMOTE_ADDR.
- Access de 60 minutos y refresh de un día. Reintentar una vez tras renovar y volver al login si falla. No reintentar automáticamente credenciales erróneas. Guardar los JWT de Android en almacenamiento privado protegido por Android Keystore, fuera de registros y copias de seguridad.

El enlace web transporta el token opaco en el fragmento de `/verify#…` o `/reset#…`. No enviarlo a analítica ni en parámetros de consulta. Abrir el enlace no consume el token. La confirmación POST sí. La verificación caduca en 24 horas y la recuperación en 30 minutos. Un nuevo envío reemplaza al anterior del mismo tipo. La base guarda una huella asociada a cuenta, propósito, correo y contraseña.

## Activación del correo

En pruebas usar EMAIL_MODE=locmem. Para pruebas manuales locales usar DEBUG=True y EMAIL_MODE=console exclusivamente en una terminal privada con datos ficticios. FRONTEND_URL debe apuntar al origen web local correcto. No copiar enlaces de consola a informes. El modo en memoria no entrega mensajes al usuario.

Antes de publicar, verificar que el proveedor ofrece una cuota gratuita suficiente, remitente verificado y SMTP con STARTTLS accesible desde el alojamiento. Configurar los registros SPF, DKIM y DMARC que indique el proveedor. Definir en el servidor EMAIL_MODE=smtp, EMAIL_HOST, EMAIL_PORT (587), EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, DEFAULT_FROM_EMAIL y FRONTEND_URL con el origen HTTPS definitivo. Mantener todo secreto fuera de Vite y Git. Probar entrega y caducidad con destinatarios autorizados. El envío SMTP se desacopla de la petición mediante una cola en memoria limitada a 32 trabajos por proceso. Confirmar soporte de hilos y salida SMTP del alojamiento. Si los bloquea, preparar una cola persistente y un trabajador autorizado o un proveedor HTTPS antes de activar el flujo. Los reinicios pueden perder mensajes en espera. Usar reenvío tras una incidencia.

## Google y Android

Configurar el mismo ID público de cliente web en GOOGLE_CLIENT_ID y VITE_GOOGLE_CLIENT_ID, autorizar orígenes exactos y reconstruir el frontend. Sin configuración, Google queda desactivado. La API verifica firma, emisor, destinatario, vencimiento, correo verificado y sub. Una cuenta creada exclusivamente con Google no tiene contraseña local. La identidad persistente es sub incluso si Google cambia su correo.

En Android registrar paquete y certificados de firma de desarrollo y publicación del mismo proyecto. Usar [Credential Manager](https://developer.android.com/identity/sign-in/credential-manager-siwg), solicitar la identidad con setServerClientId usando el cliente web y enviar GoogleIdTokenCredential.idToken a google/. No enviar el ID del cliente Android como audiencia. Para vincular, pedir consentimiento y contraseña local antes de llamar a google/link/. Los enlaces de correo pueden seguir abriéndose en web hasta configurar Android App Links verificados para ambas rutas. No se ha modificado Android.

## Favoritos personales

Con JWT de acceso, GET /api/favoritos/ devuelve una lista ordenada de objetos como `[{"ejercicio_id": 12}]`. PUT /api/favoritos/12/ añade el ejercicio existente y DELETE en esa misma URL quita la marca. Ambas operaciones son idempotentes y devuelven 204 sin cuerpo. PUT devuelve 404 para un ejercicio inexistente. El propietario se obtiene exclusivamente del JWT, incluso para entrenadores y administradores. Sin autenticación se devuelve 401. Recargar al recuperar el foco o actualizar datos. No hay sincronización push.

## Resend HTTPS en PythonAnywhere

Solo el backend utiliza Resend. Para desarrollo y ensayo mantener EMAIL_MODE=locmem. En un entorno privado autorizado, usar DEBUG=False, EMAIL_MODE=resend, FRONTEND_URL con el origen HTTPS exacto de React sin ruta, DEFAULT_FROM_EMAIL como dirección simple de un dominio verificado y RESEND_API_KEY con permiso exclusivo de envío. Guardar la clave en el entorno privado del servidor. No compartirla con Vite, Android o Git. El backend valida estos ajustes al arrancar. No probar con destinatarios reales sin autorización.

Consultar [plan gratuito](https://resend.com/pricing), [dominios](https://resend.com/docs/dashboard/domains/introduction) y [API de envío](https://resend.com/docs/api-reference/emails/send-email). Confirmar cuota, disponibilidad de dominio propio y control de DNS antes de activar. El remitente de prueba no sirve para altas públicas. Sin dominio autorizado o cuota suficiente, detener la activación. Sin extras ni cambio de plan. Desactivar seguimiento de enlaces en mensajes de autenticación y comprobar que el fragmento llega intacto.

POST HTTPS síncrono sin hilos, sin redirecciones ni reintentos automáticos. El host debe permitir la conexión mediante su proxy. Un 200 con id confirma aceptación, la entrega se prueba aparte. Ante 429, timeout o rechazo, Django registra un error genérico y conserva la respuesta pública 202. Revisar cuota y entrega y solicitar otro enlace cuando se recupere el servicio. El enlace anterior queda invalidado. Vigilar latencia y posibles diferencias de tiempo entre cuentas existentes y ausentes. No abrir el registro público sin validar ese riesgo y los límites de abuso.

En la web definir VITE_API_URL con la API HTTPS de producción y VITE_GOOGLE_CLIENT_ID con el mismo ID web que GOOGLE_CLIENT_ID en Django y FITTRACK_RELEASE_GOOGLE_ID en Android. Definir FITTRACK_RELEASE_URL explícitamente con la misma API terminada en /api/. Android necesita además su cliente OAuth asociado al paquete y certificado de firma. Sin configurar esos servicios, usar únicamente las pruebas locales documentadas.
