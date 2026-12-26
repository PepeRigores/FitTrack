import { publicAccess } from '../access';
import GoogleButton from '../components/GoogleButton';
import React, { useState, useContext } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { LogIn } from 'lucide-react';
import axios from 'axios';
import api from '../services/api';
import { AuthContext } from '../context/AuthContext';
import Card from '../components/ui/Card';
import Button from '../components/ui/Button';
import Input from '../components/ui/Input';

const Login: React.FC = () => {
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const { login, isAuthenticated } = useContext(AuthContext);
    const navigate = useNavigate();
    const [error, setError] = useState('');
    const [isLoading, setIsLoading] = useState(false);

    React.useEffect(() => {
        if (isAuthenticated) {
            navigate('/dashboard');
        }
    }, [isAuthenticated, navigate]);

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setError('');
        setIsLoading(true);
        try {
            const response = await api.post('auth/login/', { email, password });
            await login(response.data.access, response.data.refresh);
            navigate('/dashboard');
        } catch (err) {
            const status = axios.isAxiosError(err) && err.response?.status;
            setError(status === 403 ? 'Confirma tu correo para acceder. Puedes solicitar otro enlace.'
                : status === 429 ? 'Demasiados intentos. Espera unos minutos.'
                : status === 401 ? 'Correo o contraseña incorrectos.' : 'No se pudo iniciar sesión.');
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <div style={{
            minHeight: '100vh',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            backgroundColor: 'var(--background)',
            padding: '1rem'
        }}>
            <Card className="w-full max-w-md">
                <div style={{ textAlign: 'center', marginBottom: '2rem' }}>
                    <h1 style={{ fontSize: '1.5rem', fontWeight: 700, marginBottom: '0.5rem', color: 'var(--danger)' }}>Bienvenido de nuevo</h1>
                    <p style={{ color: 'var(--text-secondary)' }}>Inicia sesión en tu cuenta</p>
                </div>

                {error && (
                    <div style={{
                        backgroundColor: 'rgba(239, 68, 68, 0.1)',
                        color: 'var(--danger)',
                        padding: '0.75rem',
                        borderRadius: 'var(--radius-md)',
                        marginBottom: '1.5rem',
                        fontSize: '0.875rem'
                    }}>
                        {error}
                    </div>
                )}

                <form onSubmit={handleSubmit}>
                    <Input
                        label="Correo electrónico" type="email" autoComplete="email"
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        required
                    />
                    <Input
                        label="Contraseña"
                        type="password" autoComplete="current-password"
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        required
                    />

                    <Button
                        type="submit"
                        variant="danger"
                        isLoading={isLoading}
                        style={{ width: '100%', marginTop: '1rem' }}
                        icon={<LogIn size={20} color='gold' />}
                    >
                        Iniciar Sesión
                    </Button>
                </form>
                <GoogleButton />
                <p><Link to="/privacidad">Privacidad · Privacy</Link></p>
                <p><Link to="/reset">¿Olvidaste la contraseña?</Link></p>
                <p><Link to="/verify">Solicitar enlace de verificación</Link></p>

                {publicAccess ? (
                <div style={{ marginTop: '1.5rem', textAlign: 'center', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                    ¿No tienes cuenta?{' '}
                    <Link to="/register" style={{ color: 'var(--primary)', fontWeight: 500, marginLeft: '6px' }}>
                        Regístrate
                    </Link>
                </div>
                ) : <p>Prueba privada. Solo para cuentas invitadas. El registro aún no está abierto.</p>}
            </Card>
        </div>
    );
};

export default Login;
