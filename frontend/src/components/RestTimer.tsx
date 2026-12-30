import type { RestTimerController } from './useRestTimer';
import { Timer, Play, Pause, RotateCcw } from 'lucide-react';
import Button from './ui/Button';

const clock = (ms: number) => {
    const sec = Math.max(0, Math.ceil(ms / 1000));
    return `${Math.floor(sec / 60).toString().padStart(2, '0')}:${(sec % 60).toString().padStart(2, '0')}`;
};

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
