import { useEffect, useRef, useState } from 'react';

export function exerciseMediaUrl(value?: string): string | undefined {
    const name = value?.trim();
    if (!name) return undefined;
    if (name.startsWith('https://')) {
        try {
            const url = new URL(name);
            if (url.origin === 'https://ik.imagekit.io' && !url.search && !url.hash &&
                /^\/[A-Za-z0-9_-]+\/fittrack\/exercises\/[A-Za-z0-9_.-]+$/.test(url.pathname)) return url.href;
        } catch { /* No se muestran URLs arbitrarias. */ }
        return undefined;
    }
    if (name.includes('/') || name.includes('\\')) return undefined;
    return `/exercises/${encodeURIComponent(name)}`;
}

interface Props {
    nombre: string;
    imagen?: string;
    video?: string;
    compact?: boolean;
}

export default function ExerciseMedia({ nombre, imagen, video, compact = false }: Props) {
    const [videoFailed, setVideoFailed] = useState(false);
    const [imageFailed, setImageFailed] = useState(false);
    const [visible, setVisible] = useState(false);
    const [requested, setRequested] = useState(false);
    const wrapper = useRef<HTMLDivElement>(null);
    const player = useRef<HTMLVideoElement>(null);
    const videoSrc = exerciseMediaUrl(video);
    const imageSrc = exerciseMediaUrl(imagen);
    const showVideo = !!videoSrc && !videoFailed;
    const showImage = !!imageSrc && !imageFailed;

    useEffect(() => {
        const element = wrapper.current;
        if (!element || !showVideo) return;
        if (!('IntersectionObserver' in window)) {
            setVisible(true);
            return;
        }
        const observer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting), { threshold: 0.15 });
        observer.observe(element);
        return () => observer.disconnect();
    }, [showVideo]);

    useEffect(() => {
        if (!visible && player.current) player.current.pause();
    }, [visible]);

    if (!showVideo && !showImage) return videoFailed ? <p role="status">No se pudo cargar el vídeo.</p> : null;

    return (
        <div ref={wrapper} className={compact ? 'exercise-image-container' : undefined} style={compact ? undefined : { marginBottom: '1rem', borderRadius: 'var(--radius-md)', overflow: 'hidden', border: '1px solid var(--border)', backgroundColor: 'rgba(0,0,0,0.03)' }}>
            {showVideo ? (
                visible || requested ? <video
                    ref={player}
                    src={videoSrc}
                    poster={showImage ? imageSrc : undefined}
                    aria-label={`Vídeo de ${nombre}`}
                    autoPlay={visible && (requested || !window.matchMedia('(prefers-reduced-motion: reduce)').matches)}
                    loop muted playsInline controls preload="metadata"
                    style={{ width: '100%', maxHeight: '250px', objectFit: 'contain', display: 'block' }}
                    onError={() => setVideoFailed(true)}
                /> : <button type="button" onClick={() => setRequested(true)} aria-label={`Ver vídeo de ${nombre}`}
                    style={{ minHeight: 180, width: '100%', color: 'var(--text)', background: 'var(--surface)' }}>
                    {showImage && <img src={imageSrc} alt={nombre} loading="lazy" style={{ width: '100%', height: 'auto', maxHeight: '250px', objectFit: 'contain', display: 'block' }} onError={() => setImageFailed(true)} />}
                    ▶ Ver vídeo
                </button>
            ) : <img src={imageSrc} alt={nombre} loading="lazy" style={{ width: '100%', height: 'auto', maxHeight: '250px', objectFit: 'contain', display: 'block' }} onError={() => setImageFailed(true)} />}
        </div>
    );
}
