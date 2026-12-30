import ExerciseViewer from './ExerciseViewer';
import { Play } from 'lucide-react';
import { observeClip } from './exercisePlayback';
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react';

import { exerciseMediaUrl } from './exerciseMediaUrl';

const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
function subscribe(listener: () => void) {
    motion.addEventListener('change', listener);
    return () => motion.removeEventListener('change', listener);
}

function AnimatedFallback({ src, name, manual, onError }: { manual: boolean; src: string; name: string; onError: () => void }) {
    const reduced = useSyncExternalStore(subscribe, () => motion.matches);
    const [requested, setRequested] = useState(false);
    if ((manual || reduced) && !requested) {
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
    const [opener, setOpener] = useState<HTMLButtonElement | null>(null);
    const closeViewer = useCallback(() => setOpener(null), []);
    const [videoFailed, setVideoFailed] = useState(false);
    const [imageFailed, setImageFailed] = useState(false);
    const player = useRef<HTMLVideoElement>(null);
    const videoSrc = exerciseMediaUrl(video);
    const imageSrc = exerciseMediaUrl(imagen);
    const showVideo = !!videoSrc && !videoFailed;
    const showImage = !!imageSrc && !imageFailed;

    useEffect(() => {
        const node = player.current;
        if (node && videoSrc && !videoFailed) return observeClip(node, videoSrc, compact);
    }, [videoSrc, videoFailed, compact]);

    if (!videoSrc && !imageSrc) return null;
    const animated = showImage && /\.gif$/i.test(imageSrc);
    const poster = showImage && !animated ? imageSrc : undefined;
    return (
        <div className={compact ? 'exercise-media exercise-image-container' : 'exercise-media'}>
            {showVideo ? (
                <>
                    <video ref={player} poster={poster} aria-label={`Vídeo de ${nombre}`}
                        aria-hidden={!compact} loop muted playsInline controls={compact} preload="metadata"
                        onError={() => setVideoFailed(true)} />
                    {!compact && (
                        <button className="exercise-play" type="button" aria-label={`Reproducir ${nombre}`}
                            aria-haspopup="dialog" onClick={event => {
                                history.pushState({ ...history.state, exerciseViewer: true }, '');
                                setOpener(event.currentTarget);
                            }}>
                            <span><Play size={18} fill="currentColor" aria-hidden /> Reproducir</span>
                        </button>
                    )}
                </>
            ) : animated ? (
                <AnimatedFallback manual={!compact} src={imageSrc} name={nombre} onError={() => setImageFailed(true)} />
            ) : showImage ? (
                <img src={imageSrc} alt={nombre} loading="lazy" onError={() => setImageFailed(true)} />
            ) : <span role="status">No se pudo cargar el contenido.</span>}
            {opener && videoSrc && <ExerciseViewer name={nombre} src={videoSrc} opener={opener} onClose={closeViewer} />}
        </div>
    );
}
