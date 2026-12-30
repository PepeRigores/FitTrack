// One coordinator for the catalog and workout detail. Manual playback takes priority.
type Clip = {
    visible: number;
    automatic: boolean;
    userPaused: boolean;
};

const clips = new Map<HTMLVideoElement, Clip>();
const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
let timer: number | undefined;
const limit = 2;

function pause(video: HTMLVideoElement, clip: Clip) {
    clip.automatic = false;
    video.pause();
}

function settle() {
    const candidates = [...clips].filter(([video, clip]) =>
        !document.hidden && !motion.matches && video.muted && !clip.userPaused &&
        clip.visible >= 0.7 && (video.paused || clip.automatic));
    const manual = [...clips].filter(([video, clip]) => !video.paused && !clip.automatic);
    const selected = new Set(candidates.sort((a, b) => b[1].visible - a[1].visible)
        .slice(0, Math.max(0, limit - manual.length)).map(([video]) => video));

    for (const [video, clip] of clips) {
        if (clip.automatic && !selected.has(video)) pause(video, clip);
    }
    for (const video of selected) {
        if (!video.paused) continue;
        const clip = clips.get(video)!;
        clip.automatic = true;
        void video.play().catch(() => {
            if (clip.automatic && video.paused) {
                clip.automatic = false;
                clip.userPaused = true;
            }
        });
    }
}

function schedule() {
    window.clearTimeout(timer);
    timer = window.setTimeout(settle, 180);
}

function preferenceChanged() {
    for (const [video, clip] of clips) {
        if (document.hidden || (motion.matches && clip.automatic)) pause(video, clip);
    }
    schedule();
}

export function observeClip(video: HTMLVideoElement, src: string) {
    const clip: Clip = { visible: 0, automatic: false, userPaused: false };
    if (!clips.size) {
        document.addEventListener('scroll', schedule, { passive: true, capture: true });
        document.addEventListener('visibilitychange', preferenceChanged);
        motion.addEventListener('change', preferenceChanged);
    }
    clips.set(video, clip);

    // Keep the native player and last frame. Only assign the source once near the viewport.
    const load = () => {
        if (!video.hasAttribute('src')) video.src = src;
    };
    const manualPause = () => {
        if (video.paused && clip.visible > 0 && !document.hidden && clip.automatic) {
            clip.userPaused = true;
            clip.automatic = false;
            schedule();
        }
    };
    const playing = () => {
        if (!clip.automatic) {
            clip.userPaused = true; // Manual playback must never restart itself.
            const others = [...clips].filter(([other]) => other !== video && !other.paused)
                .sort((a, b) => Number(b[1].automatic) - Number(a[1].automatic));
            while (others.length >= limit) pause(...others.shift()!);
        }
    };
    video.addEventListener('pause', manualPause);
    video.addEventListener('play', playing);
    video.addEventListener('focus', load);

    let near: IntersectionObserver | undefined;
    let visibility: IntersectionObserver | undefined;
    if ('IntersectionObserver' in window) {
        near = new IntersectionObserver(entries => {
            if (entries.some(entry => entry.isIntersecting)) {
                load();
                near?.disconnect();
            }
        }, { rootMargin: '220px 0px' });
        visibility = new IntersectionObserver(entries => {
            const entry = entries[entries.length - 1];
            clip.visible = entry.isIntersecting ? entry.intersectionRatio : 0;
            if (clip.visible > 0) load();
            if (!clip.visible || (clip.automatic && clip.visible < 0.5)) pause(video, clip);
            schedule();
        }, { threshold: [0, 0.01, 0.5, 0.7, 0.9, 1] });
        near.observe(video);
        visibility.observe(video);
    } else {
        video.preload = 'none';
        load();
    }
    return () => {
        near?.disconnect();
        visibility?.disconnect();
        video.removeEventListener('focus', load);
        video.removeEventListener('pause', manualPause);
        video.removeEventListener('play', playing);
        pause(video, clip);
        clips.delete(video);
        if (clips.size) schedule();
        else {
            window.clearTimeout(timer);
            document.removeEventListener('scroll', schedule, true);
            document.removeEventListener('visibilitychange', preferenceChanged);
            motion.removeEventListener('change', preferenceChanged);
        }
    };
}
