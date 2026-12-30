import { useCallback, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { X } from 'lucide-react';

interface ViewerProps {
    name: string;
    src: string;
    opener: HTMLButtonElement;
    onClose: () => void;
}

export default function ExerciseViewer({ name, src, opener, onClose }: ViewerProps) {
    const dialog = useRef<HTMLDialogElement>(null);
    const video = useRef<HTMLVideoElement>(null);
    const [failed, setFailed] = useState(false);

    const close = useCallback(() => {
        video.current?.pause();
        if (history.state?.exerciseViewer) history.back();
        else onClose();
    }, [onClose]);

    useLayoutEffect(() => {
        const modal = dialog.current!;
        const media = video.current!;
        const root = document.documentElement;
        const { scrollX, scrollY } = window;
        const overflow = root.style.overflow;
        const restore = history.scrollRestoration;
        history.scrollRestoration = 'manual';
        root.style.overflow = 'hidden';
        const nativeDialog = typeof modal.showModal === 'function';
        const escape = (event: KeyboardEvent) => { if (event.key === 'Escape') close(); };
        if (nativeDialog) modal.showModal();
        else {
            modal.setAttribute('open', '');
            modal.querySelector('button')?.focus({ preventScroll: true });
            window.addEventListener('keydown', escape);
        }
        media.muted = true;
        void media.play().catch(() => { /* The native play control remains available. */ });

        const back = () => onClose();
        const hidden = () => { if (document.hidden) media.pause(); };
        window.addEventListener('popstate', back);
        document.addEventListener('visibilitychange', hidden);
        return () => {
            window.removeEventListener('popstate', back);
            document.removeEventListener('visibilitychange', hidden);
            media.pause();
            window.removeEventListener('keydown', escape);
            if (nativeDialog) modal.close();
            else modal.removeAttribute('open');
            root.style.overflow = overflow;
            history.scrollRestoration = restore;
            opener.focus({ preventScroll: true });
            window.scrollTo({ left: scrollX, top: scrollY, behavior: 'instant' });
        };
    }, [opener, onClose, close]);

    return createPortal(
        <dialog ref={dialog} className="exercise-viewer" aria-modal="true" aria-label={name}
            onCancel={event => { event.preventDefault(); close(); }}>
            <header>
                <strong>{name}</strong>
                <button type="button" onClick={close}><X size={20} aria-hidden /> Cerrar</button>
            </header>
            <video ref={video} src={src} aria-label={`Vídeo de ${name}`} muted loop playsInline
                controls onError={() => setFailed(true)} />
            {failed && <p role="alert">No se pudo cargar el vídeo.</p>}
        </dialog>,
        document.body,
    );
}
