import { useContext, useEffect, useRef, useState } from 'react';
import axios from 'axios';
import { AuthContext } from '../context/AuthContext';
import api from '../services/api';

interface Identity {
    initialize(options: { client_id: string; callback: (result: { credential: string }) => void }): void;
    renderButton(node: HTMLElement, options: { text: string; locale: string }): void;
}

declare global {
    interface Window { google?: { accounts: { id: Identity } } }
}

const clientId = import.meta.env.VITE_GOOGLE_CLIENT_ID?.trim();
let ready: Promise<void> | undefined;

function loadGoogle() {
    return ready ??= new Promise<void>((resolve, reject) => {
        const script = document.createElement('script');
        script.src = 'https://accounts.google.com/gsi/client';
        script.onload = () => resolve();
        script.onerror = reject;
        document.head.appendChild(script);
    });
}

export default function GoogleButton({ link = false }: { link?: boolean } = {}) {
    const container = useRef<HTMLDivElement>(null);
    const password = useRef<HTMLInputElement>(null);
    const consent = useRef<HTMLInputElement>(null);
    const { login, user } = useContext(AuthContext);
    const [error, setError] = useState('');

    const disabled = !clientId || (link && user?.google_linked);
    useEffect(() => {
        if (disabled) return;
        let active = true;
        loadGoogle().then(() => {
            if (!active || !container.current) return;
            const id = window.google?.accounts.id;
            if (!id) throw new Error();
            id.initialize({
                client_id: clientId,
                callback: async ({ credential }) => {
                    if (!active) return;
                    try {
                        if (link) {
                            if (!password.current?.value || !consent.current?.checked) {
                                setError('Introduce tu contraseña y acepta la vinculación.');
                                return;
                            }
                            await api.post('auth/google/link/', {
                                credential, password: password.current.value, consent: true,
                            });
                            window.dispatchEvent(new Event('profile-refresh'));
                            return;
                        }
                        const { data } = await api.post('auth/google/', { credential });
                        if (active) await login(data.access, data.refresh);
                    } catch (e) {
                        setError(axios.isAxiosError(e) && e.response?.status === 409
                            ? 'Usa tu método original. Puedes vincular Google desde Estadísticas.'
                            : 'No se pudo acceder con Google.');
                    }
                },
            });
            id.renderButton(container.current, { text: 'continue_with', locale: 'es' });
        }).catch(() => setError('Google no está disponible.'));
        return () => { active = false; };
    }, [disabled, link, login]);

    if (!clientId) return null;
    if (disabled) return <p role="status">Google vinculado</p>;
    return <div style={{ marginTop: '1rem' }}>
        {link && <>
            <h3>Vincular Google</h3>
            <p>Usa la misma dirección que en Fitness Tracker.</p>
            <input ref={password} type="password" autoComplete="current-password"
                aria-label="Contraseña actual" placeholder="Contraseña actual" />
            <p><label><input type="checkbox" ref={consent} /> Autorizo el acceso con esta cuenta de Google.</label></p>
        </>}
        <div ref={container} aria-label="Continuar con Google" />
        {error && <p role="alert">{error}</p>}
    </div>;
}
