import React, { useEffect, useState, useCallback, useRef } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Plus, Trash2, Pencil, Timer } from 'lucide-react';
import { isAxiosError } from 'axios';
import Layout from '../components/Layout';
import Card from '../components/ui/Card';
import Button from '../components/ui/Button';
import Modal from '../components/ui/Modal';
import ExerciseMedia from '../components/ExerciseMedia';
import RestTimer from '../components/RestTimer';
import {useRestTimer} from '../components/useRestTimer';
import {getEntrenamientoById,getEjercicioById,createRegistro,updateRegistro,deleteRegistro} from '../services/api';
import type { Entrenamiento, Ejercicio, RegistroEjercicio, SerieEjercicio } from '../types';

const unitLabel = (unit?: string) => unit === 'minutos' || unit === 'min' ? 'Minutos' : unit === 'km' ? 'Kilómetros' : 'Repeticiones';
const countUnit = (unit?: string) => unit === 'minutos' || unit === 'min' ? 'min' : unit === 'km' ? 'km' : 'reps';
const baseSeries = (unit?: string): SerieEjercicio[] => Array.from({length:unit === 'minutos' || unit === 'min' || unit === 'km' ? 1:3}, () => ({cantidad:unit==='km'?1:10,peso:0,descanso:60}));
const rowsFor = (record: RegistroEjercicio): SerieEjercicio[] => record.detalle_series?.length ? record.detalle_series : Array.from({length:Math.max(1,Math.min(100,record.series))},()=>({cantidad:record.cantidad,peso:record.peso,descanso:record.descanso ?? null}));
const errorMessage = (error: unknown) => {
    if (isAxiosError(error)) {
        const details = error.response?.data;
        if (typeof details === 'string') return 'No se pudo guardar. Inténtalo de nuevo.';
        if (details && typeof details === 'object') {
            const strings: string[]=[];
            const walk=(value:unknown)=>{if(typeof value==='string') strings.push(value); else if(value && typeof value==='object') Object.values(value).forEach(walk);};
            walk(details);
            if (strings.length) return strings.join(' ');
        }
    }
    return 'No se pudo guardar el ejercicio. Inténtalo de nuevo.';
};
const numericStyle: React.CSSProperties = {width:'100%',minWidth:0,padding:'0.65rem 0.35rem',borderRadius:6,border:'1px solid var(--border)',background:'var(--surface)',color:'var(--text)',fontSize:'1rem',textAlign:'center'};
const cellStyle: React.CSSProperties = {padding:'0.4rem 0.35rem',textAlign:'center',borderBottom:'1px solid var(--border)',whiteSpace:'nowrap'};

const WorkoutDetail: React.FC = () => {
    const { id } = useParams<{ id: string }>();
    const navigate = useNavigate();
    const [searchParams, setSearchParams] = useSearchParams();
    const [workout, setWorkout] = useState<Entrenamiento | null>(null);
    const [selectedExercise, setSelectedExercise] = useState<Pick<Ejercicio,'id'|'nombre'|'unidad'> | null>(null);
    const [editing, setEditing] = useState<number | null>(null);
    const [draft, setDraft] = useState<SerieEjercicio[]>(baseSeries());
    const [isLoading, setIsLoading] = useState(true);
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [isSaving,setIsSaving]=useState(false);
    const [saveError,setSaveError]=useState('');
    const [loadError,setLoadError]=useState('');
    const timer=useRestTimer();
    const timerPanel=useRef<HTMLDivElement>(null);

    const fetchData = useCallback(async () => {
        if (!id) return;
        try {
            setWorkout(await getEntrenamientoById(Number(id)));
            setLoadError('');
        } catch {setLoadError('No se pudo cargar el entrenamiento.');}
        finally {setIsLoading(false);}
    }, [id]);

    useEffect(() => {void fetchData();}, [fetchData]);
    const exerciseParam=searchParams.get('newExerciseId');
    useEffect(() => {
        if (!exerciseParam) return;
        let active=true;
        getEjercicioById(Number(exerciseParam)).then(exercise=>{
            if(!active)return;
            setSelectedExercise(exercise);
            setDraft(baseSeries(exercise.unidad));
            setEditing(null);setSaveError('');setIsModalOpen(true);
        }).catch(()=>{if(active)setLoadError('No se pudo cargar el ejercicio seleccionado.');});
        return ()=>{active=false;};
    },[exerciseParam]);

    const closeModal=()=>{
        if(isSaving)return;
        setIsModalOpen(false);setSelectedExercise(null);setEditing(null);setSaveError('');
        if(exerciseParam){const params=new URLSearchParams(searchParams);params.delete('newExerciseId');setSearchParams(params,{replace:true});}
    };
    const changeRow=(index:number,field:keyof Pick<SerieEjercicio,'cantidad'|'peso'|'descanso'>,value:string) => {
        setDraft(old=>old.map((row,i)=>i===index?{...row,[field]:field==='descanso'&&value===''?null:Number(value)}:row));
    };
    const addRow=()=>setDraft(old=>old.length>=100?old:[...old,{cantidad:old.at(-1)?.cantidad??10,peso:old.at(-1)?.peso??0,descanso:old.at(-1)?.descanso??60}]);
    const beginEdit=(record:RegistroEjercicio)=>{
        setSelectedExercise({id:record.ejercicio,nombre:record.ejercicio_nombre||'Ejercicio',unidad:record.ejercicio_unidad||'reps'});
        setDraft(rowsFor(record).map(row=>({...row})));setEditing(record.id);setSaveError('');setIsModalOpen(true);
    };

    const handleSave=async (event:React.FormEvent)=>{
        event.preventDefault();
        if(!workout||!selectedExercise||isSaving)return;
        setIsSaving(true);setSaveError('');
        try {
            const detail=draft.map(({cantidad,peso,descanso})=>({cantidad,peso,descanso:descanso??null}));
            const result=editing===null?await createRegistro({entrenamiento:workout.id,ejercicio:selectedExercise.id,detalle_series:detail}):await updateRegistro(editing,{detalle_series:detail});
            if(!result.detalle_series || result.detalle_series.length!==detail.length ||
               result.detalle_series.some((row,index)=>row.cantidad!==detail[index].cantidad||row.peso!==detail[index].peso||row.descanso!==detail[index].descanso)){
                throw new Error('El servidor no devolvió las series guardadas');
            }
            await fetchData();
            setIsModalOpen(false);setSelectedExercise(null);setEditing(null);
            if(exerciseParam){const params=new URLSearchParams(searchParams);params.delete('newExerciseId');setSearchParams(params,{replace:true});}
        }catch(error){setSaveError(errorMessage(error));}finally{setIsSaving(false);}
    };
    const handleDelete=async (registroId:number)=>{
        if(window.confirm('¿Eliminar este ejercicio del entrenamiento?')){
            try{await deleteRegistro(registroId);await fetchData();}catch{setLoadError('No se pudo eliminar el ejercicio.');}
        }
    };
    const selectExercise=()=>{
        if(!workout)return;
        navigate(`/ejercicios?selectMode=true&workoutId=${id}&existingExercises=${workout.registros.map(r=>r.ejercicio).join(',')}`);
    };
    const startRest=(row:SerieEjercicio,label:string)=>{
        timer.start((row.descanso??0)>0?row.descanso!:60,label);
        if(!isModalOpen)timerPanel.current?.scrollIntoView({block:'nearest',behavior:'smooth'});
    };

    if(isLoading)return <div>Cargando...</div>;
    if(!workout)return <Layout><p role="alert">{loadError||'Entrenamiento no encontrado'}</p><Button onClick={()=>navigate('/entrenamientos')}>Volver</Button></Layout>;
    return <Layout>
        <div style={{display:'flex',justifyContent:'space-between',alignItems:'center',flexWrap:'wrap',gap:'1rem',marginBottom:'1.5rem'}}>
            <div>
                <h1 style={{fontSize:'2rem',fontWeight:700,marginBottom:8,display:'flex',gap:10,flexWrap:'wrap',alignItems:'baseline'}}>
                    {new Date(workout.fecha).toLocaleDateString()}
                    <time style={{fontSize:'1.5rem',fontWeight:600,color:'var(--success)'}}>{new Date(workout.fecha).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})}</time>
                </h1>
                <p style={{fontSize:'1.125rem'}}>{workout.lugar}</p>
            </div>
            <Button onClick={selectExercise} icon={<Plus size={20}/>}>Añadir ejercicio</Button>
        </div>
        {loadError&&<p role="alert" style={{color:'var(--danger)'}}>{loadError}</p>}
        <div ref={timerPanel} style={{position:'sticky',top:0,zIndex:10}}>{!isModalOpen&&<RestTimer timer={timer}/>}</div>
        <div style={{display:'grid',gap:'1.5rem'}}>
            {workout.registros.map(record=><Card key={record.id}>
                <div className="exercise-card-content">
                    {(record.ejercicio_imagen||record.ejercicio_video)&&<ExerciseMedia key={JSON.stringify([record.ejercicio_imagen,record.ejercicio_video])} compact nombre={record.ejercicio_nombre||'Ejercicio'} imagen={record.ejercicio_imagen} video={record.ejercicio_video}/>}
                    <div className="exercise-info-container" style={{minWidth:0}}>
                        <div style={{display:'flex',justifyContent:'space-between',gap:8,alignItems:'center',flexWrap:'wrap',marginBottom:12}}>
                            <h3 style={{fontSize:'1.2rem',fontWeight:600}}>{record.ejercicio_nombre}</h3>
                            <div style={{display:'flex',gap:6}}>
                                <Button variant="secondary" size="sm" onClick={()=>beginEdit(record)} icon={<Pencil size={15}/>}>Editar series</Button>
                                <Button variant="ghost" size="sm" aria-label={`Eliminar ${record.ejercicio_nombre}`} onClick={()=>handleDelete(record.id)} style={{color:'var(--danger)'}}><Trash2 size={18}/></Button>
                            </div>
                        </div>
                        <div style={{overflowX:'auto'}}>
                            <table style={{width:'100%',borderCollapse:'collapse',fontSize:'0.9rem'}}>
                                <thead style={{color:'var(--text-secondary)'}}><tr>{['Serie',unitLabel(record.ejercicio_unidad),'Peso','Descanso',''].map((text,index)=><th key={index} scope="col" style={cellStyle}>{text}</th>)}</tr></thead>
                                <tbody>{rowsFor(record).map((row,index)=><tr key={index}>
                                    <th scope="row" style={cellStyle}>{index+1}</th>
                                    <td style={cellStyle}>{row.cantidad} {countUnit(record.ejercicio_unidad)}</td>
                                    <td style={cellStyle}>{row.peso} kg</td>
                                    <td style={cellStyle}>{row.descanso??'–'}{row.descanso!=null?' s':''}</td>
                                    <td style={cellStyle}><Button variant="ghost" size="sm" aria-label={`Iniciar descanso de ${record.ejercicio_nombre}, serie ${index+1}`} title="Iniciar descanso" onClick={()=>startRest(row,`${record.ejercicio_nombre} · Serie ${index+1}`)}><Timer size={17}/></Button></td>
                                </tr>)}</tbody>
                            </table>
                        </div>
                    </div>
                </div>
            </Card>)}
            {workout.registros.length===0&&<div style={{textAlign:'center',padding:'2rem',border:'2px dashed var(--border)',borderRadius:'var(--radius-lg)'}}>
                <p>No hay ejercicios añadidos aún.</p><Button variant="ghost" onClick={selectExercise}>Añade tu primer ejercicio</Button>
            </div>}
            <div><Button variant="ghost" onClick={()=>navigate('/entrenamientos')} icon={<ArrowLeft size={20}/>}>Volver a entrenamientos</Button></div>
        </div>
        <Modal isOpen={isModalOpen} onClose={closeModal} title={editing===null?'Añadir ejercicio':'Editar series'}>
            <div style={{position:'sticky',top:0,zIndex:2}}><RestTimer timer={timer}/></div>
            <form onSubmit={handleSave}>
                <h3 style={{marginBottom:12,fontSize:'1.15rem',fontWeight:600}}>{selectedExercise?.nombre}</h3>
                <p style={{fontSize:'0.85rem',color:'var(--text-secondary)',marginBottom:12}}>Personaliza cada serie. Añadir otra copia los valores de la última.</p>
                <div style={{display:'grid',gap:12}}>
                    {draft.map((row,index)=><fieldset key={index} style={{border:'1px solid var(--border)',borderRadius:8,padding:10}}>
                        <legend style={{fontWeight:600,padding:'0 4px'}}>Serie {index+1}</legend>
                        <div style={{display:'grid',gridTemplateColumns:'repeat(3,minmax(0,1fr))',gap:6}}>
                            <label style={{fontSize:'0.8rem',display:'grid',gap:4}}>{unitLabel(selectedExercise?.unidad)}<input aria-label={`Serie ${index+1}: ${unitLabel(selectedExercise?.unidad)}`} type="number" min={selectedExercise?.unidad==='reps'?1:0.1} step={selectedExercise?.unidad==='reps'?1:0.1} max={100000} required style={numericStyle} value={row.cantidad} onChange={e=>changeRow(index,'cantidad',e.target.value)}/></label>
                            <label style={{fontSize:'0.8rem',display:'grid',gap:4}}>Peso (kg)<input aria-label={`Serie ${index+1}: peso`} type="number" min={0} step="any" max={10000} required style={numericStyle} value={row.peso} onChange={e=>changeRow(index,'peso',e.target.value)}/></label>
                            <label style={{fontSize:'0.8rem',display:'grid',gap:4}}>Descanso (s)<input aria-label={`Serie ${index+1}: descanso`} type="number" min={0} max={86400} step={1} style={numericStyle} value={row.descanso??''} onChange={e=>changeRow(index,'descanso',e.target.value)}/></label>
                        </div>
                        <div style={{display:'flex',justifyContent:'space-between',gap:4,marginTop:8,flexWrap:'wrap'}}>
                            <Button type="button" variant="secondary" size="sm" icon={<Timer size={16}/>} onClick={()=>startRest(row,`${selectedExercise?.nombre||'Ejercicio'} · Serie ${index+1}`)}>Descansar</Button>
                            <Button type="button" variant="ghost" size="sm" disabled={draft.length<=1||isSaving} aria-label={`Quitar serie ${index+1}`} onClick={()=>setDraft(old=>old.filter((_,i)=>i!==index))}><Trash2 size={16}/></Button>
                        </div>
                    </fieldset>)}
                </div>
                <Button type="button" variant="secondary" icon={<Plus size={18}/>} style={{width:'100%',marginTop:12}} disabled={draft.length>=100||isSaving} onClick={addRow}>Añadir serie</Button>
                {saveError&&<p style={{color:'var(--danger)',marginTop:12}} role="alert">{saveError}</p>}
                <div style={{display:'flex',justifyContent:'flex-end',gap:8,marginTop:16,flexWrap:'wrap'}}>
                    <Button type="button" variant="ghost" disabled={isSaving} onClick={closeModal}>Cancelar</Button>
                    <Button type="submit" isLoading={isSaving}>{editing===null?'Guardar ejercicio':'Guardar cambios'}</Button>
                </div>
            </form>
        </Modal>
    </Layout>;
};
export default WorkoutDetail;
