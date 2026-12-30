import axios from 'axios';

const localHosts = new Set(['localhost', '127.0.0.1', '[::1]']);
const localMode = import.meta.env.DEV || localHosts.has(window.location.hostname);

function resolveApiUrl(configured?: string): string {
    const target = configured?.trim() || (localMode ? '' : 'https://rigores.pythonanywhere.com/api/');
    let url: URL;
    try {
        url = new URL(target);
        if (url.username || url.password || url.search || url.hash ||
            !['http:', 'https:'].includes(url.protocol) ||
            (localMode && (!localHosts.has(url.hostname) || !/\/api\/?$/.test(url.pathname)))) {
            throw new Error('URL no permitida');
        }
    } catch {
        const message = localMode
            ? 'Configura VITE_API_URL con una API local explícita (http://127.0.0.1:8000/api/) y reinicia Vite.'
            : 'VITE_API_URL no válida';
        (document.getElementById('root') ?? document.body).textContent = message;
        throw new Error(message);
    }
    if (!localMode && url.protocol !== 'https:') throw new Error('La API pública requiere HTTPS');
    return url.href.endsWith('/') ? url.href : url.href + '/';
}

const API_URL = resolveApiUrl(import.meta.env.VITE_API_URL);

const api = axios.create({
    baseURL: API_URL,
    headers: {
        'Content-Type': 'application/json',
    },
});

api.interceptors.request.use(
    (config) => {
        const token = localStorage.getItem('token');
        if (token && (!config.url?.startsWith('auth/') ||
            config.url === 'auth/me/' || config.url === 'auth/google/link/')) {
            config.headers['Authorization'] = `Bearer ${token}`;
        }
        return config;
    },
    (error) => {
        return Promise.reject(error);
    }
);

api.interceptors.response.use(
    (response) => response,
    async (error) => {
        const originalRequest = error.config;
        if (error.response?.status === 401 && originalRequest.headers.Authorization && !originalRequest._retry) {
            originalRequest._retry = true;
            const refreshToken = localStorage.getItem('refreshToken');
            try {
                if (refreshToken) {
                    const response = await axios.post(`${API_URL}auth/refresh/`, {
                        refresh: refreshToken,
                    });
                    if (refreshToken !== localStorage.getItem('refreshToken')) return Promise.reject(error);
                    localStorage.setItem('token', response.data.access);
                    if (originalRequest.url !== 'auth/me/') window.dispatchEvent(new Event('profile-refresh'));
                    return api(originalRequest);
                }
            } catch (refreshError) {
                if (refreshToken !== localStorage.getItem('refreshToken') ||
                    !axios.isAxiosError(refreshError) || refreshError.response?.status !== 401) {
                    return Promise.reject(refreshError);
                }
                localStorage.removeItem('token');
                localStorage.removeItem('refreshToken');
                window.location.href = '/login';
            }
        }
        return Promise.reject(error);
    }
);

export default api;

// Types
import type { Ejercicio, Entrenamiento, RegistroEjercicio } from '../types';

// Exercises
export const getEjercicios = async () => {
    const response = await api.get<Ejercicio[]>('ejercicios/');
    return response.data;
};

export const getEjercicioById = async (id: number) => {
    const response = await api.get<Ejercicio>(`ejercicios/${id}/`);
    return response.data;
};

export interface ExerciseUploadFiles {
    imagen?: File;
    video?: File;
}

export const getExerciseMediaConfig = async () => {
    const response = await api.get<{enabled: boolean; image_limit: number; video_limit: number}>('ejercicios/media_config/');
    return response.data;
};

const exerciseBody = (data: Partial<Ejercicio>, files?: ExerciseUploadFiles) => {
    if (!files?.imagen && !files?.video) return data;
    const form = new FormData();
    for (const key of ['nombre', 'categoria', 'tipo', 'unidad', 'imagen', 'video', 'musculo_principal', 'nivel', 'tipo_movimiento', 'consejos'] as const) {
        if (data[key] !== undefined && data[key] !== null) form.append(key, String(data[key]));
    }
    // DRF ListField lee los campos repetidos de FormData.
    for (const key of ['musculos_secundarios', 'equipamiento'] as const) {
        data[key]?.forEach(value => form.append(key, value));
        if (data[key]?.length === 0) form.append(key, '');
    }
    if (files.imagen) form.append('imagen_archivo', files.imagen);
    if (files.video) form.append('video_archivo', files.video);
    return form;
};

export const createEjercicio = async (data: Omit<Ejercicio, 'id'>, files?: ExerciseUploadFiles) => {
    const body = exerciseBody(data, files);
    const response = await api.post<Ejercicio>('ejercicios/', body,
        body instanceof FormData ? { headers: { 'Content-Type': 'multipart/form-data' } } : undefined);
    return response.data;
};

export const updateEjercicio = async (id: number, data: Partial<Ejercicio>, files?: ExerciseUploadFiles) => {
    const body = exerciseBody(data, files);
    const response = await api.patch<Ejercicio>(`ejercicios/${id}/`, body,
        body instanceof FormData ? { headers: { 'Content-Type': 'multipart/form-data' } } : undefined);
    return response.data;
};

export const deleteEjercicio = async (id: number) => {
    await api.delete(`ejercicios/${id}/`);
};

// Workouts
export const getEntrenamientos = async () => {
    const response = await api.get<Entrenamiento[]>('entrenamientos/');
    return response.data;
};

export const getEntrenamientoById = async (id: number) => {
    const response = await api.get<Entrenamiento>(`entrenamientos/${id}/`);
    return response.data;
};

export const createEntrenamiento = async (data: Partial<Entrenamiento>) => {
    const response = await api.post<Entrenamiento>('entrenamientos/', data);
    return response.data;
};

export const updateEntrenamiento = async (id: number, data: Partial<Entrenamiento>) => {
    const response = await api.patch<Entrenamiento>(`entrenamientos/${id}/`, data);
    return response.data;
};

export const deleteEntrenamiento = async (id: number) => {
    await api.delete(`entrenamientos/${id}/`);
};

// Registros (Exercises in Workout)
export const getRegistros = async () => {
    const response = await api.get<RegistroEjercicio[]>('registros/');
    return response.data;
};

export const createRegistro = async (data: Partial<RegistroEjercicio>) => {
    const response = await api.post<RegistroEjercicio>('registros/', data);
    return response.data;
};

export const updateRegistro = async (id: number, data: Partial<RegistroEjercicio>) => {
    const response = await api.patch<RegistroEjercicio>(`registros/${id}/`, data);
    return response.data;
};

export const deleteRegistro = async (id: number) => {
    await api.delete(`registros/${id}/`);
};

// Stats
export const getEstadisticas = async () => {
    const response = await api.get('estadisticas/');
    return response.data;
};

export const getFavorites = async () =>
    (await api.get<{ ejercicio_id: number }[]>('favoritos/')).data.map(row => row.ejercicio_id);

export const setFavorite = (id: number, enabled: boolean) =>
    api.request({ method: enabled ? 'PUT' : 'DELETE', url: `favoritos/${id}/` });

export async function suggestExercise(fields: FormData) {
    // Public form, independent of the signed-in session and token refresh.
    const response = await axios.post(`${API_URL}contacto/`, Object.fromEntries(fields), {
        timeout: 12000, validateStatus: () => true,
    });
    if (response.status === 202 && typeof response.data?.simulated === 'boolean') {
        return response.data.simulated ? 'simulated' : 'sent';
    }
    if (response.status === 429) return 'limited';
    if ([400, 413].includes(response.status)) return 'invalid';
    return 'failed';
}
