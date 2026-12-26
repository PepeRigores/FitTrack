import { Link, useSearchParams } from 'react-router-dom';

const es = [
    ['Tu cuenta y tus entrenamientos', 'Fitness Tracker comparte la misma cuenta en la web y Android. Guardamos tu correo, identificador, permisos y, si usas contraseña, su hash. Usamos estos datos para darte acceso, verificar el correo y recuperar la cuenta. Guardamos tus favoritos, entrenamientos, fechas, lugares, notas y registros para sincronizarlos y calcular tus estadísticas. Los ejercicios que publican entrenadores y administradores forman parte del catálogo común.'],
    ['Google opcional', 'Al iniciar sesión con Google recibimos un token de identidad. Comprobamos su validez y usamos el identificador estable de Google y el correo verificado. No necesitamos acceso a Gmail ni a tus contactos. Vincular una cuenta existente requiere confirmación. Al cargar el botón web, el navegador se conecta a Google. La portada también incorpora un mapa de Google que puede transmitir datos de conexión.'],
    ['Dispositivo y alojamiento', 'La web usa almacenamiento local para los tokens de sesión. En Android el token de acceso se mantiene en memoria y el de renovación se cifra en el dispositivo. Cierra sesión en dispositivos compartidos. Vercel sirve la web y PythonAnywhere aloja la API y la base de datos. Los servicios pueden registrar datos técnicos como la IP. Limitamos solicitudes para evitar abusos.'],
    ['Sugerencias y correo', 'Usamos Resend para verificaciones, recuperación y sugerencias. El envío se realiza desde Irlanda. Según Resend, el contenido y los registros se almacenan en Estados Unidos. Si sugieres un ejercicio, el mensaje y los datos opcionales de nombre y correo llegan al buzón de Gmail del titular. El formulario no guarda una copia en la base de la aplicación ni envía una respuesta automática. No incluyas datos de salud o de acceso.'],
    ['Conservación y consultas', 'Las cuentas pendientes de verificación también pueden quedar guardadas. Los enlaces de verificación caducan a las 24 horas y los de recuperación a los 30 minutos. La caducidad del enlace no elimina la cuenta. Para limitar el abuso se usan contadores temporales y marcas de tiempo de intentos de envío. Puedes escribir al titular para consultar qué datos tratamos, solicitar una corrección o preguntar cómo ejercer otros derechos aplicables.'],
    ['Solicitar el borrado', 'Escribe a José Conesa desde el correo de tu cuenta e indica si quieres eliminar la cuenta, entrenamientos o una sugerencia. Para localizar un mensaje puedes indicar la fecha aproximada. No envíes contraseñas ni códigos. La solicitud se revisa manualmente y puede requerir comprobar la titularidad. Los mensajes, registros técnicos y copias de seguridad pueden conservarse por separado. No se ha fijado un plazo de eliminación.'],
];
const en = [
    ['Your account and workouts', 'Fitness Tracker uses one account on the web and Android. We store your email, identifier, permissions and a password hash if you use a password. These support sign-in, email verification and account recovery. We store favorites, workouts, dates, locations, notes and exercise logs to sync your activity and calculate statistics. Exercises published by coaches and administrators are part of the shared catalog.'],
    ['Optional Google sign-in', 'We validate a Google identity token and use your stable Google identifier and verified email. We do not need access to Gmail or contacts. Linking an existing account requires confirmation. Loading the web button connects your browser to Google. The embedded Google map on the homepage may also transmit connection data.'],
    ['Devices and hosting', 'The website keeps session tokens in local storage. Android keeps the access token in memory and encrypts the refresh token on your device. Sign out on shared devices. Vercel serves the website and PythonAnywhere hosts the API and database. Services may log technical data such as IP addresses. We limit requests to prevent abuse.'],
    ['Suggestions and email', 'We use Resend for verification, account recovery and suggestions. Email is sent from Ireland. According to Resend, message content and logs are stored in the United States. Your suggestion and optional name and email go to the owner’s Gmail inbox. The form does not store a copy in the app database or send an automatic reply. Do not include health information or sign-in details.'],
    ['Retention and inquiries', 'Accounts awaiting verification may also remain stored. Verification links expire after 24 hours and password reset links after 30 minutes. Link expiry does not delete an account. We use temporary counters and timestamps of email attempts to limit abuse. Contact the owner to ask about the data we process, request a correction or ask how to exercise other applicable rights.'],
    ['Request deletion', 'Email José Conesa from your account address and specify whether you want your account, workouts or a suggestion deleted. An approximate date may help identify a message. Never send passwords or codes. Requests are reviewed manually and may require ownership checks. Messages, technical logs and backups may be retained separately. No deletion timeframe has been set.'],
];

export default function Privacy() {
    const email = import.meta.env.VITE_PRIVACY_EMAIL?.trim() || 'pepe.rigores@gmail.com';
    const [params] = useSearchParams();
    const english = params.get('lang') === 'en';
    return (
        <main lang={english ? 'en' : 'es'} style={{ background: 'white', color: '#20242a', minHeight: '100vh' }}>
            <article style={{ maxWidth: 760, margin: 'auto', padding: '36px 22px', lineHeight: 1.7 }}>
                <nav><Link to="/">Fitness Tracker</Link> · <Link to="?lang=es" lang="es">Español</Link> · <Link to="?lang=en" lang="en">English</Link></nav>
                <h1 style={{ fontSize: '2rem', marginTop: 32 }}>{english ? 'Privacy' : 'Privacidad'}</h1>
                <p style={{ color: 'inherit' }}>
                    {english ? 'Service owner' : 'Titular del servicio'} · José Conesa · <a href={`mailto:${email}`}>{email}</a>
                </p>
                {(english ? en : es).map(([title, body]) => (
                    <section key={title}>
                        <h2 style={{ fontSize: '1.3rem', marginTop: 28 }}>{title}</h2>
                        <p style={{ color: 'inherit' }}>{body}</p>
                    </section>
                ))}
                <a href={`mailto:${email}`}>{email}</a> · <a href="https://resend.com/security/gdpr">Resend GDPR</a>
            </article>
        </main>
    );
}
