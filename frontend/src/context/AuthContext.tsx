import { createContext, useState, useCallback, useEffect, type ReactNode } from 'react';
import api from '../services/api';

interface Profile {
    id: number;
    username: string;
    email: string;
    google_linked: boolean;
    role: 'usuario' | 'entrenador' | 'admin';
}

interface AuthContextType {
    user: Profile | null;
    login: (token: string, refreshToken: string) => Promise<void>;
    logout: () => void;
    isAuthenticated: boolean;
}

// eslint-disable-next-line react-refresh/only-export-components
export const AuthContext = createContext<AuthContextType>({
    user: null,
    login: async () => {},
    logout: () => {},
    isAuthenticated: false,
});

export const AuthProvider = ({ children }: { children: ReactNode }) => {
    const [user, setUser] = useState<Profile | null>(null);
    const [loading, setLoading] = useState(Boolean(localStorage.getItem('token')));

    const logout = useCallback(() => {
        localStorage.removeItem('token');
        localStorage.removeItem('refreshToken');
        setUser(null);
    }, []);

    const sync = useCallback(async () => {
        const session = localStorage.getItem('refreshToken');
        if (!session) return;
        const { data } = await api.get<Profile>('auth/me/');
        if (session === localStorage.getItem('refreshToken')) setUser(data);
    }, []);

    useEffect(() => {
        const reload = () => sync().catch(() => setUser(null));
        reload().finally(() => setLoading(false));
        const changeSession = (event: StorageEvent) => {
            if (!event.key || event.key === 'refreshToken') window.location.reload();
        };
        window.addEventListener('storage', changeSession);
        window.addEventListener('focus', reload);
        window.addEventListener('profile-refresh', reload);
        return () => {
            window.removeEventListener('storage', changeSession);
            window.removeEventListener('focus', reload);
            window.removeEventListener('profile-refresh', reload);
        };
    }, [sync]);

    const login = useCallback(async (token: string, refreshToken: string) => {
        localStorage.setItem('token', token);
        localStorage.setItem('refreshToken', refreshToken);
        try {
            await sync();
        } catch (error) {
            logout();
            throw error;
        }
    }, [logout, sync]);

    if (loading) return <p>Comprobando sesión…</p>;
    return (
        <AuthContext.Provider value={{ user, login, logout, isAuthenticated: !!user }}>
            {children}
        </AuthContext.Provider>
    );
};
