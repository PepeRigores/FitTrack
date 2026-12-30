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
