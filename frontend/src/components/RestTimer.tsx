import { useEffect, useState } from 'react';
import { Timer, Play, Pause, RotateCcw } from 'lucide-react';
import Button from './ui/Button';

const clamp = (seconds: number) => Math.min(86400, Math.max(1, Math.round(seconds || 60)));
type State = { seconds: number; leftMs: number; deadline: number | null; label: string };
const initial: State = { seconds: 60, leftMs: 60000, deadline: null, label: '' };
const clock = (ms: number) => {
    const sec = Math.max(0, Math.ceil(ms / 1000));
    return `${Math.floor(sec / 60).toString().padStart(2, '0')}:${(sec % 60).toString().padStart(2, '0')}`;
};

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

export default function RestTimer({timer}: {timer: RestTimerController}) {
    const {state,left,start,pause,resume,reset,setSeconds}=timer;
    const running=state.deadline!==null, finished=left===0, resumable=!running && left>0 && left<state.seconds*1000;
    return <section aria-label="Temporizador de descanso" style={{padding:14,border:'1px solid var(--border)',borderRadius:'var(--radius-lg)',backgroundColor:'var(--surface)',marginBottom:16,boxShadow:'var(--shadow-md)'}}>
        <div style={{display:'flex',alignItems:'center',gap:8,flexWrap:'wrap'}}>
            <Timer size={20} aria-hidden="true"/>
            <strong>Descanso</strong>
            <span style={{fontSize:'1.55rem',fontWeight:700,fontVariantNumeric:'tabular-nums',color:finished?'var(--success)':'var(--text)'}} role="timer" aria-label="Tiempo restante">{clock(left)}</span>
            <span role="status" style={{fontSize:'0.85rem',color:finished?'var(--success)':'var(--text-secondary)'}}>{finished?'¡Descanso terminado!':running?'En marcha':resumable?'En pausa':'Preparado'}</span>
        </div>
        {state.label && <p style={{margin:'4px 0',fontSize:'0.85rem'}}>{state.label}</p>}
        <div style={{height:5,borderRadius:6,background:'var(--border)',margin:'8px 0',overflow:'hidden'}}><div style={{height:'100%',width:`${Math.min(100,left/(state.seconds*1000)*100)}%`,background:'var(--primary)'}}/></div>
        <div style={{display:'flex',flexWrap:'wrap',alignItems:'center',gap:8}}>
            <label style={{display:'flex',gap:5,alignItems:'center',fontSize:'0.85rem'}}>Segundos
                <input type="number" value={state.seconds} min={1} max={86400} disabled={running} onChange={event=>setSeconds(Number(event.target.value))} style={{width:85,border:'1px solid var(--border)',borderRadius:6,padding:7,color:'var(--text)',background:'var(--surface)'}}/>
            </label>
            {running ? <Button type="button" size="sm" variant="secondary" onClick={pause} icon={<Pause size={15}/>}>Pausar</Button> :
                <Button type="button" size="sm" onClick={resumable?resume:()=>start()} icon={<Play size={15}/>}>{resumable?'Reanudar':'Iniciar'}</Button>}
            <Button type="button" variant="ghost" size="sm" onClick={reset} icon={<RotateCcw size={15}/>}>Reiniciar</Button>
        </div>
    </section>;
}
