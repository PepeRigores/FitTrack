import { observeClip } from './exercisePlayback';
import { useEffect, useRef, useState, useSyncExternalStore } from 'react';

import { exerciseMediaUrl } from './exerciseMediaUrl';

const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
function subscribe(listener: () => void) {
    motion.addEventListener('change', listener);
    return () => motion.removeEventListener('change', listener);
}

function AnimatedFallback({ src, name, onError }: { src: string; name: string; onError: () => void }) {
    const reduced = useSyncExternalStore(subscribe, () => motion.matches);
    const [requested, setRequested] = useState(false);
    if (reduced && !requested) {
        return <button type="button" onClick={() => setRequested(true)}>Ver animación de {name}</button>;
    }
    return <img src={src} alt={name} loading="lazy" onError={onError} />;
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
    const player = useRef<HTMLVideoElement>(null);
    const videoSrc = exerciseMediaUrl(video);
    const imageSrc = exerciseMediaUrl(imagen);
    const showVideo = !!videoSrc && !videoFailed;
    const showImage = !!imageSrc && !imageFailed;

    useEffect(() => {
        const node = player.current;
        if (node && videoSrc && !videoFailed) return observeClip(node, videoSrc);
    }, [videoSrc, videoFailed]);

    if (!videoSrc && !imageSrc) return null;
    const animated = showImage && /\.gif$/i.test(imageSrc);
    const poster = showImage && !animated ? imageSrc : undefined;
    return (
        <div className={compact ? 'exercise-media exercise-image-container' : 'exercise-media'}>
            {showVideo ? (
                <video ref={player} poster={poster} aria-label={`Vídeo de ${nombre}`}
                    loop muted playsInline controls preload="metadata"
                    onError={() => setVideoFailed(true)} />
            ) : animated ? (
                <AnimatedFallback src={imageSrc} name={nombre} onError={() => setImageFailed(true)} />
            ) : showImage ? (
                <img src={imageSrc} alt={nombre} loading="lazy" onError={() => setImageFailed(true)} />
            ) : <span role="status">No se pudo cargar el contenido.</span>}
        </div>
    );
}
