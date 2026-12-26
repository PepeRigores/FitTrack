import { useState, type FormEvent } from 'react';
import { Link, useLocation } from 'react-router-dom';
import axios from 'axios';
import api from '../services/api';
import Card from '../components/ui/Card';
import Input from '../components/ui/Input';
import Button from '../components/ui/Button';

export default function EmailAction({ verify = false }: { verify?: boolean }) {
    const { hash } = useLocation();
    return <EmailForm key={hash} verify={verify} token={hash.slice(1)} />;
}

function EmailForm({ verify, token }: { verify: boolean; token: string }) {
    const [value, setValue] = useState('');
    const [confirm, setConfirm] = useState('');
    const [busy, setBusy] = useState(false);
    const [message, setMessage] = useState('');
    const [error, setError] = useState('');
    const endpoint = verify ? (token ? 'verify/' : 'verify/resend/') : (token ? 'reset/confirm/' : 'reset/');

    async function submit(event: FormEvent) {
        event.preventDefault();
        if (token && !verify && value !== confirm) {
            setError('Las contraseñas no coinciden.');
            return;
        }
        setBusy(true);
        setError('');
        try {
            await api.post('auth/' + endpoint, token ? { token, password: value } : { email: value });
            setMessage(!token ? 'Si procede, recibirás un enlace. Revisa también el correo no deseado.'
                : verify ? 'Correo verificado. Ya puedes iniciar sesión.' : 'Contraseña actualizada. Inicia sesión de nuevo.');
            setValue('');
            setConfirm('');
        } catch (err) {
            const response = axios.isAxiosError(err) ? err.response : undefined;
            setError(response?.status === 429 ? 'Demasiados intentos. Espera unos minutos.'
                : response?.data?.password ? 'Usa al menos 8 caracteres y evita contraseñas comunes.'
                : response?.status === 400 && token ? 'Enlace caducado, ya usado o contraseña incorrecta.'
                : 'No se pudo completar la solicitud. Inténtalo de nuevo.');
        } finally {
            setBusy(false);
        }
    }

    return <div style={{ display: 'grid', placeItems: 'center', minHeight: '100vh', padding: '1rem' }}>
        <Card className="w-full max-w-md">
            <h1 style={{ fontSize: '1.5rem', color: 'var(--danger)' }}>
                {verify ? 'Verificar el correo' : 'Recuperar la contraseña'}
            </h1>
            {message ? <p role="status">{message}</p> : <form onSubmit={submit}>
                {error && <p role="alert">{error}</p>}
                <Input label={!token ? 'Correo electrónico' : verify ? 'Contraseña de tu cuenta' : 'Nueva contraseña'}
                    type={token ? 'password' : 'email'} autoComplete={!token ? 'email' : verify ? 'current-password' : 'new-password'}
                    required value={value} onChange={e => setValue(e.target.value)} />
                {token && !verify && <Input type="password" autoComplete="new-password" required
                    label="Confirmar contraseña" value={confirm} onChange={e => setConfirm(e.target.value)} />}
                <Button type="submit" variant="danger" isLoading={busy}>
                    {!token ? 'Solicitar enlace' : verify ? 'Verificar correo' : 'Guardar contraseña'}
                </Button>
                {token && <p><Link reloadDocument to={verify ? '/verify' : '/reset'}>Solicitar otro enlace</Link></p>}
            </form>}
            <p><Link to="/login">Iniciar sesión</Link></p>
        </Card>
    </div>;
}
