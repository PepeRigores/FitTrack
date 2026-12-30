import { useEffect, useState } from 'react';

const clamp = (seconds: number) => Math.min(86400, Math.max(1, Math.round(seconds || 60)));
type State = { seconds: number; leftMs: number; deadline: number | null; label: string };
const initial: State = { seconds: 60, leftMs: 60000, deadline: null, label: '' };

export function useRestTimer() {
    const [state, setState] = useState<State>(initial);
    const [now, setNow] = useState(Date.now);
    const left = state.deadline === null ? state.leftMs : Math.max(0, state.deadline - now);
    useEffect(() => {
        if (state.deadline === null) return;
        const deadline = state.deadline;
        const tick = () => {
            const current = Date.now();
            setNow(current);
            if (current >= deadline) {
                setState(old => old.deadline === deadline ? {...old, deadline:null, leftMs:0} : old);
            }
        };
        tick();
        const handle = window.setInterval(tick, 250);
        document.addEventListener('visibilitychange', tick);
        return () => {window.clearInterval(handle); document.removeEventListener('visibilitychange', tick);};
    }, [state.deadline]);
    const start = (seconds = state.seconds, label = '') => {
        const duration = clamp(seconds);
        const current = Date.now();
        setNow(current);
        setState({seconds:duration,leftMs:duration*1000,deadline:current+duration*1000,label});
    };
    const pause = () => setState(old => old.deadline === null ? old : {...old, leftMs:Math.max(0,old.deadline-Date.now()),deadline:null});
    const resume = () => {
        const current = Date.now();
        setNow(current);
        setState(old => old.leftMs > 0 && old.deadline === null ? {...old,deadline:current+old.leftMs}:old);
    };
    const reset = () => setState(old => ({...old,deadline:null,leftMs:old.seconds*1000,label:''}));
    const setSeconds = (seconds: number) => {
        const duration = clamp(seconds);
        setState(old => old.deadline !== null ? old : {seconds:duration,leftMs:duration*1000,deadline:null,label:''});
    };
    return {state, left, start, pause, resume, reset, setSeconds};
}

export type RestTimerController = ReturnType<typeof useRestTimer>;
