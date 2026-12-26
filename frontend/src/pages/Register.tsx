import GoogleButton from '../components/GoogleButton';
import React, { useState, useContext, useEffect } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { UserPlus } from 'lucide-react';
import axios from 'axios';
import api from '../services/api';
import Card from '../components/ui/Card';
import Button from '../components/ui/Button';
import Input from '../components/ui/Input';
import { AuthContext } from '../context/AuthContext';

const Register: React.FC = () => {
    const [formData, setFormData] = useState({
        email: '',
        password: '',
        confirmPassword: ''
    });
    const [sent, setSent] = useState(false);
    const [error, setError] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const navigate = useNavigate();
    const { isAuthenticated } = useContext(AuthContext);

    useEffect(() => {
        if (isAuthenticated) {
            navigate('/dashboard');
        }
    }, [isAuthenticated, navigate]);

    const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        setFormData({
            ...formData,
            [e.target.name]: e.target.value
        });
    };

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setError('');

        if (formData.password !== formData.confirmPassword) {
            setError('Las contraseñas no coinciden');
            return;
        }

        setIsLoading(true);
        try {
            await api.post('auth/register/', {
                email: formData.email,
                password: formData.password
            });
            setSent(true);
        } catch (err) {
            const status = axios.isAxiosError(err) && err.response?.status;
            setError(status === 429 ? 'Espera unos minutos antes de volver a intentarlo.'
                : status === 400 ? 'Revisa el correo y usa una contraseña de al menos 8 caracteres, poco común y distinta de tu correo.'
                : 'No se pudo completar el registro.');
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <main className="auth-page">
            <Card className="auth-card">
                <div style={{ textAlign: 'center', marginBottom: '2rem' }}>
                    <h1 style={{ fontSize: '1.5rem', fontWeight: 700, marginBottom: '0.5rem', color: 'var(--danger)' }}>Crear Cuenta</h1>
                    <p style={{ color: 'var(--text-secondary)' }}>Únete a Fitness Tracker hoy</p>
                </div>

                {error && (
                    <p role="alert">{error}</p>
                )}

                {sent ? <div role="status">
                    <p>Si procede, recibirás un enlace de verificación. Revisa también el correo no deseado.</p>
                    <Link to="/verify">Solicitar otro enlace</Link>
                </div> : <form onSubmit={handleSubmit}>
                    <Input
                        label="Correo Electrónico"
                        type="email"
                        name="email"
                        value={formData.email}
                        onChange={handleChange}
                        required
                    />
                    <Input
                        label="Contraseña"
                        type="password" autoComplete="new-password"
                        name="password"
                        value={formData.password}
                        onChange={handleChange}
                        required
                    />
                    <Input
                        label="Confirmar Contraseña"
                        type="password" autoComplete="new-password"
                        name="confirmPassword"
                        value={formData.confirmPassword}
                        onChange={handleChange}
                        required
                    />

                    <Button
                        type="submit"
                        variant="danger"
                        isLoading={isLoading}
                        style={{ width: '100%', marginTop: '1rem', color: 'white' }}
                        icon={<UserPlus size={20}  />}
                    >
                        Registrarse
                    </Button>
                </form>}
                <p><Link to="/privacidad">Privacidad · Privacy</Link></p>
                <GoogleButton />

                <div style={{ marginTop: '1.5rem', textAlign: 'center', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                    ¿Ya tienes cuenta?{' '}
                    <Link to="/login" style={{ fontWeight: 500, marginLeft: '6px' }}>
                        Inicia Sesión
                    </Link>
                </div>
            </Card>
        </main>
    );
};

export default Register;
