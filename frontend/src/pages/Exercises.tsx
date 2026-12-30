import { AuthContext } from '../context/AuthContext';
import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Heart, Plus, Edit2, Trash2, Search, CheckCircle } from 'lucide-react';
import Layout from '../components/Layout';
import Card from '../components/ui/Card';
import Button from '../components/ui/Button';
import Input from '../components/ui/Input';
import Modal from '../components/ui/Modal';
import { getFavorites, setFavorite, getEjercicios, createEjercicio, updateEjercicio, deleteEjercicio } from '../services/api';
import type { Ejercicio } from '../types';
import { getExerciseMediaConfig, type ExerciseUploadFiles } from '../services/api';
import ExerciseMedia from '../components/ExerciseMedia';
import { isAxiosError } from 'axios';

const normalizeSearch = (value: string) => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('es');
const collator = new Intl.Collator('es');
const optionsOf = (values: (string | undefined)[]) => [...new Set(values.filter((value): value is string => !!value))].sort(collator.compare);
const filterStyle: React.CSSProperties = {
    width: '100%', padding: '0.7rem', border: '1px solid var(--border)', borderRadius: 'var(--radius-md)',
    backgroundColor: 'var(--surface)', color: 'var(--text)'
};
const LEVELS = ['Principiante','Intermedio','Avanzado'];
const MOVEMENTS = ['Compuesto','Aislamiento','Movilidad','Recuperación'];
const MUSCLES = ['Pectorales','Deltoides','Deltoides posteriores','Manguito rotador','Tríceps','Bíceps','Antebrazos','Trapecios','Espalda alta','Espalda media','Dorsales','Lumbares','Abdominales','Oblicuos','Glúteos','Cuádriceps','Isquiotibiales','Aductores','Abductores','Gemelos','Tibial anterior','Flexores de cadera','Banda iliotibial','Cuello','Palma','Planta del pie','Columna torácica','Cuerpo completo'];
const EQUIPMENT = ['Barra','Mancuernas','Banco','Polea','Máquina','Barra de dominadas','Paralelas','Barra Z','Discos','Fitball','Rodillo de espuma','Pelota de masaje','Peso corporal','Banda elástica','Kettlebell','Otro'];
const Filter = ({label, value, options, emptyLabel = 'Todos', onChange}: {label: string; value: string; options: string[]; emptyLabel?:string; onChange: (value: string) => void;}) => <label style={{display:'grid',gap:4,fontSize:'0.85rem',fontWeight:500}}>
    {label}<select style={filterStyle} value={value} onChange={event => onChange(event.target.value)}><option value="">{emptyLabel}</option>{options.map(option => <option key={option}>{option}</option>)}</select>
</label>;
const MultiOptions = ({label, values, options, onChange}: {label:string;values:string[];options:string[];onChange:(values:string[])=>void}) => <fieldset style={{border:'1px solid var(--border)',borderRadius:8,padding:10,marginBottom:16}}>
    <legend>{label}</legend><div style={{display:'flex',flexWrap:'wrap',gap:10}}>{optionsOf([...options,...values]).map(value => <label key={value} style={{display:'inline-flex',gap:5,alignItems:'center',fontSize:'0.85rem'}}><input type="checkbox" checked={values.includes(value)} onChange={event=>onChange(event.target.checked ? [...values,value] : values.filter(v=>v!==value))}/>{value}</label>)}</div>
</fieldset>;

const Exercises: React.FC = () => {
    const { user } = React.useContext(AuthContext);
    const canEdit = user?.role === 'admin' || user?.role === 'entrenador';
    const navigate = useNavigate();
    const [searchParams] = useSearchParams();
    const selectMode = searchParams.get('selectMode') === 'true';
    const workoutId = searchParams.get('workoutId');
    const existingExercisesParam = searchParams.get('existingExercises');
    const existingExercises = existingExercisesParam
        ? new Set(existingExercisesParam.split(',').map(Number))
        : new Set<number>();
    const [exercises, setExercises] = useState<Ejercicio[]>([]);
    const [onlyFavorites, showFavorites] = useState(false);
    const [selection, setSelection] = useState<{ owner: number, ids: number[] }>();
    const [failed, setFailed] = useState(false);
    const [saving, setSaving] = useState(false);
    const favorites = selection && selection.owner === user?.id ? selection.ids : undefined;
    const [searchTerm, setSearchTerm] = useState('');
    const [category, setCategory] = useState('');
    const [muscle, setMuscle] = useState('');
    const [equipment, setEquipment] = useState('');
    const [level, setLevel] = useState('');
    const [movement, setMovement] = useState('');
    const [exerciseType, setExerciseType] = useState('');

    const [isLoading, setIsLoading] = useState(true);
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [currentExercise, setCurrentExercise] = useState<Partial<Ejercicio>>({});
    const [isSaving, setIsSaving] = useState(false);
    const [mediaConfig, setMediaConfig] = useState<{enabled: boolean; image_limit: number; video_limit: number} | null>(null);
    const [files, setFiles] = useState<ExerciseUploadFiles>({});
    const [saveError, setSaveError] = useState('');
    const [page, setPage] = useState(1);
    const [selectingId, setSelectingId] = useState<number | null>(null);

    useEffect(() => {
        fetchExercises();
    }, []);

    useEffect(() => {
        if (!user || saving) return;
        let current = true;
        let version = 0;
        const sync = async () => {
            const request = ++version;
            try {
                const ids = await getFavorites();
                if (current && request === version) {
                    setSelection({ owner: user.id, ids });
                    setFailed(false);
                }
            } catch {
                if (current && request === version) setFailed(true);
            }
        };
        void sync();
        window.addEventListener('focus', sync);
        return () => { current = false; window.removeEventListener('focus', sync); };
    }, [user, saving, onlyFavorites]);

    const [writeError, setWriteError] = useState(false);
    const toggle = async (id: number) => {
        if (!favorites || saving || !user) return;
        setSaving(true);
        setWriteError(false);
        const enabled = !favorites.includes(id);
        try {
            await setFavorite(id, enabled);
            setSelection({ owner: user.id, ids: enabled ? [...favorites, id] : favorites.filter(x => x !== id) });
        } catch {
            setWriteError(true);
        } finally {
            setSaving(false);
        }
    };

    const lowerTerm = normalizeSearch(searchTerm.trim());
    const filteredExercises = exercises.filter(ex =>
        (!onlyFavorites || favorites?.includes(ex.id)) &&
        (!category || ex.categoria === category) &&
        (!muscle || ex.musculo_principal === muscle || ex.musculos_secundarios?.includes(muscle)) &&
        (!equipment || ex.equipamiento?.includes(equipment)) &&
        (!level || ex.nivel === level) &&
        (!movement || ex.tipo_movimiento === movement) &&
        (!exerciseType || ex.tipo === exerciseType) &&
        [ex.nombre, ex.categoria, ex.musculo_principal, ...(ex.musculos_secundarios || []), ...(ex.equipamiento || [])].some(value => value && normalizeSearch(value).includes(lowerTerm))
    );
    const clearFilters = () => { setSearchTerm(''); setCategory(''); setMuscle(''); setEquipment(''); setLevel(''); setMovement(''); setExerciseType(''); setPage(1); };


    const pageSize = 24;
    const pages = Math.max(1, Math.ceil(filteredExercises.length / pageSize));
    const currentPage = Math.min(page, pages);
    const visibleExercises = filteredExercises.slice((currentPage - 1) * pageSize, currentPage * pageSize);

    const fetchExercises = async () => {
        try {
            const data = await getEjercicios();
            setExercises(data);
        } catch (error) {
            console.error('Error fetching exercises:', error);
        } finally {
            setIsLoading(false);
        }
    };

    const handleSave = async (e: React.FormEvent) => {
        e.preventDefault();
        setSaveError('');
        setIsSaving(true);
        try {
            if (currentExercise.id) {
                await updateEjercicio(currentExercise.id, currentExercise, files);
            } else {
                await createEjercicio(currentExercise as Omit<Ejercicio, 'id'>, files);
            }
            await fetchExercises();
            setIsModalOpen(false);
            setCurrentExercise({});
        } catch (error) {
            const details = isAxiosError(error) ? error.response?.data : null;
            const messages = details && typeof details === 'object' ? Object.values(details).flat().filter(x => typeof x === 'string').join(' ') : '';
            setSaveError(messages || 'No se pudo guardar el ejercicio. Inténtalo de nuevo.');
        } finally {
            setIsSaving(false);
        }
    };

    const handleDelete = async (id: number) => {
        if (window.confirm('¿Estás seguro de que deseas eliminar este ejercicio?')) {
            try {
                await deleteEjercicio(id);
                setExercises(exercises.filter(ex => ex.id !== id));
            } catch {
                window.alert('No se pudo eliminar. Los ejercicios con registros están protegidos.');
            }
        }
    };

    const openModal = (exercise?: Ejercicio) => {
        setFiles({});
        setSaveError('');
        setMediaConfig(null);
        void getExerciseMediaConfig().then(setMediaConfig).catch(() => setMediaConfig(null));
        setCurrentExercise(exercise || {
            nombre: '',
            categoria: 'Pecho',
            tipo: 'Fuerza',
            unidad: 'reps',
            imagen: '',
            video: ''
        });
        setIsModalOpen(true);
    };

    const handleSelect = (exercise: Ejercicio) => {
        setSelectingId(exercise.id);
        navigate(`/entrenamientos/${workoutId}?newExerciseId=${exercise.id}`);
    };

    return (
        <Layout>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '2rem', flexWrap: 'wrap', gap: '1rem' }}>
                <h1 style={{ fontSize: '2rem', fontWeight: 700 }}>{selectMode ? 'Selecciona un Ejercicio' : 'Ejercicios'}</h1>
                {canEdit && <Button onClick={() => openModal()} icon={<Plus size={20} />}>
                    Crear ejercicio
                </Button>}
            </div>

            <div style={{ marginBottom: '2rem' }}>
                <div style={{ position: 'relative', maxWidth: '500px' }}>
                    <Search style={{ position: 'absolute', left: '1rem', top: '50%', transform: 'translateY(-50%)', color: 'var(--primary)' }} size={20} />
                    <Input
                        placeholder="Nombre, músculo o equipamiento…"
                        aria-label="Buscar ejercicios"
                        value={searchTerm}
                        onChange={(e) => { setSearchTerm(e.target.value); setPage(1); }}
                        style={{ paddingLeft: '3rem' }}
                    />
                </div>
            </div>

            <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fit,minmax(140px,1fr))',gap:12,marginBottom:16}}>
                <Filter label="Grupo muscular" value={category} options={optionsOf(exercises.map(ex=>ex.categoria))} onChange={value=>{setCategory(value);setPage(1);}}/>
                <Filter label="Músculo" value={muscle} options={optionsOf(exercises.flatMap(ex=>[ex.musculo_principal,...(ex.musculos_secundarios || [])]))} onChange={value=>{setMuscle(value);setPage(1);}}/>
                <Filter label="Equipamiento" value={equipment} options={optionsOf(exercises.flatMap(ex=>ex.equipamiento || []))} onChange={value=>{setEquipment(value);setPage(1);}}/>
                <Filter label="Nivel" value={level} options={LEVELS} onChange={value=>{setLevel(value);setPage(1);}}/>
                <Filter label="Tipo" value={exerciseType} options={optionsOf(exercises.map(ex=>ex.tipo))} onChange={value=>{setExerciseType(value);setPage(1);}}/>
                <Filter label="Movimiento" value={movement} options={MOVEMENTS} onChange={value=>{setMovement(value);setPage(1);}}/>
            </div>
            <div style={{display:'flex',justifyContent:'space-between',alignItems:'center',marginBottom:16,gap:12}}>
                <p aria-live="polite" style={{margin:0}}>{filteredExercises.length} de {exercises.length} ejercicios</p>
                <Button variant="secondary" size="sm" onClick={clearFilters}>Limpiar filtros</Button>
            </div>
            {!isLoading && !filteredExercises.length && !onlyFavorites && <p>No hay ejercicios que coincidan con los filtros.</p>}
            <div role="group" aria-label="Filtrar ejercicios" style={{ display: 'flex', gap: 8, marginBottom: 20 }}>
                <Button variant={onlyFavorites ? 'secondary' : 'primary'} aria-pressed={!onlyFavorites} onClick={() => { showFavorites(false); setPage(1); }}>Todos</Button>
                <Button variant={onlyFavorites ? 'primary' : 'secondary'} aria-pressed={onlyFavorites} onClick={() => { showFavorites(true); setPage(1); }}>Favoritos</Button>
            </div>
            {(failed || writeError) && <p role="alert">No se pudieron sincronizar tus favoritos. Vuelve a intentarlo.</p>}
            {onlyFavorites && favorites && !failed && !isLoading && !filteredExercises.length && <p>No hay favoritos que mostrar.</p>}
            {isLoading ? (
                <div>Cargando...</div>
            ) : (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: '1.5rem' }}>
                    {visibleExercises.map((exercise) => (
                        <Card key={exercise.id} title={exercise.nombre}>
                            <Button size="sm" variant="secondary" disabled={!favorites || saving}
                                aria-pressed={!!favorites?.includes(exercise.id)}
                                aria-label={`Favorito: ${exercise.nombre}`}
                                style={{ marginBottom: 10, alignSelf: 'start' }}
                                icon={<Heart size={16} fill={favorites?.includes(exercise.id) ? 'currentColor' : 'none'} />}
                                onClick={() => toggle(exercise.id)}>
                                {favorites?.includes(exercise.id) ? 'Quitar de favoritos' : 'Añadir a favoritos'}
                            </Button>
                            <ExerciseMedia key={JSON.stringify([exercise.imagen, exercise.video])} nombre={exercise.nombre} imagen={exercise.imagen} video={exercise.video} />

                            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', marginBottom: '1.5rem' }}>
                                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                                    <span style={{ color: 'var(--text-secondary)' }}>Categoría:</span>
                                    <span style={{ fontWeight: 500 }}>{exercise.categoria}</span>
                                </div>
                                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                                    <span style={{ color: 'var(--text-secondary)' }}>Tipo:</span>
                                    <span style={{ fontWeight: 500 }}>{exercise.tipo}</span>
                                </div>
                                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                                    <span style={{ color: 'var(--text-secondary)' }}>Unidad:</span>
                                    <span style={{ fontWeight: 500 }}>{exercise.unidad}</span>
                                </div>
                            </div>

                            <div style={{display:'grid',gap:6,marginBottom:12,fontSize:'0.85rem'}}>
                                {exercise.musculo_principal && <span><strong>Músculo:</strong> {exercise.musculo_principal}</span>}
                                {!!exercise.musculos_secundarios?.length && <span><strong>Secundarios:</strong> {exercise.musculos_secundarios.join(', ')}</span>}
                                {!!exercise.equipamiento?.length && <span><strong>Equipamiento:</strong> {exercise.equipamiento.join(', ')}</span>}
                                {exercise.nivel && <span><strong>Nivel:</strong> {exercise.nivel}{exercise.tipo_movimiento ? ' · '+exercise.tipo_movimiento:''}</span>}
                                {exercise.consejos && <details><summary style={{cursor:'pointer'}}>Consejos de técnica</summary><ul>{exercise.consejos.split('\n').filter(Boolean).map((tip,index)=><li key={index}>{tip}</li>)}</ul>{exercise.catalog_key?.startsWith('gymplan:') && <small>Animación de referencia generada con IA · GymPlan (CC0)</small>}</details>}
                            </div>
                            <div style={{ display: 'flex', gap: '1rem', marginTop: 'auto' }}>
                                {selectMode ? (
                                    existingExercises.has(exercise.id) ? (
                                        <Button
                                            variant="secondary"
                                            size="sm"
                                            disabled
                                            icon={<CheckCircle size={16} />}
                                            style={{ width: '100%', opacity: 0.7, cursor: 'not-allowed' }}
                                        >
                                            Añadido
                                        </Button>
                                    ) : (
                                        <Button
                                            variant="primary"
                                            size="sm"
                                            onClick={() => handleSelect(exercise)}
                                            icon={<CheckCircle size={16} />}
                                            disabled={selectingId === exercise.id}
                                            style={{ width: '100%', backgroundColor: 'var(--success)', borderColor: 'var(--success)' }}
                                        >
                                            {selectingId === exercise.id ? 'Seleccionando...' : 'Seleccionar'}
                                        </Button>
                                    )
                                ) : (
                                    <>
                                        {canEdit && <Button variant="secondary" size="sm" onClick={() => openModal(exercise)} icon={<Edit2 size={16} />}>
                                            Editar
                                        </Button>}
                                        {user?.role === 'admin' && <Button variant="danger" size="sm" onClick={() => handleDelete(exercise.id)} icon={<Trash2 size={16} />}>
                                            Eliminar
                                        </Button>}
                                    </>
                                )}
                            </div>
                        </Card>
                    ))}
                </div>
            )}

            {pages > 1 && <div role="navigation" aria-label="Páginas de ejercicios" style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', gap: 12, marginTop: 24 }}>
                <Button variant="secondary" disabled={currentPage === 1} onClick={() => setPage(currentPage - 1)}>Anterior</Button>
                <span>Página {currentPage} de {pages}</span>
                <Button variant="secondary" disabled={currentPage === pages} onClick={() => setPage(currentPage + 1)}>Siguiente</Button>
            </div>}

            <Modal
                isOpen={canEdit && isModalOpen}
                onClose={() => { if (!isSaving) setIsModalOpen(false); }}
                title={currentExercise.id ? 'Editar Ejercicio' : 'Nuevo Ejercicio'}
            >
                <form onSubmit={handleSave}>
                    <Input
                        label="Nombre"
                        value={currentExercise.nombre || ''}
                        onChange={(e) => setCurrentExercise({ ...currentExercise, nombre: e.target.value })}
                        required
                    />

                    <div style={{ marginBottom: '1rem' }}>
                        <label style={{ display: 'block', marginBottom: '0.5rem', fontSize: '0.875rem', fontWeight: 500, color: 'var(--text-secondary)' }}>
                            Categoría
                        </label>
                        <select
                            value={currentExercise.categoria || 'Pecho'}
                            onChange={(e) => setCurrentExercise({ ...currentExercise, categoria: e.target.value })}
                            style={{
                                width: '100%',
                                padding: '0.75rem 1rem',
                                borderRadius: 'var(--radius-md)',
                                border: '1px solid var(--border)',
                                backgroundColor: 'var(--surface)',
                                color: 'var(--text)',
                                fontSize: '1rem',
                                outline: 'none'
                            }}
                        >
                            {['Pecho', 'Espalda', 'Piernas', 'Hombros', 'Brazos', 'Cardio', 'Core', 'Otro'].map(cat => (
                                <option key={cat} value={cat}>{cat}</option>
                            ))}
                        </select>
                    </div>

                    <div style={{ marginBottom: '1rem' }}>
                        <label style={{ display: 'block', marginBottom: '0.5rem', fontSize: '0.875rem', fontWeight: 500, color: 'var(--text-secondary)' }}>
                            Tipo
                        </label>
                        <select
                            value={currentExercise.tipo || 'Fuerza'}
                            onChange={(e) => setCurrentExercise({ ...currentExercise, tipo: e.target.value })}
                            style={{
                                width: '100%',
                                padding: '0.75rem 1rem',
                                borderRadius: 'var(--radius-md)',
                                border: '1px solid var(--border)',
                                backgroundColor: 'var(--surface)',
                                color: 'var(--text)',
                                fontSize: '1rem',
                                outline: 'none'
                            }}
                        >
                            {['Fuerza', 'Cardio', 'Flexibilidad', 'Calistenia', 'Yoga'].map(type => (
                                <option key={type} value={type}>{type}</option>
                            ))}
                        </select>
                    </div>

                    <div style={{ marginBottom: '1rem' }}>
                        <label style={{ display: 'block', marginBottom: '0.5rem', fontSize: '0.875rem', fontWeight: 500, color: 'var(--text-secondary)' }}>
                            Unidad
                        </label>
                        <select
                            value={currentExercise.unidad || 'reps'}
                            onChange={(e) => setCurrentExercise({ ...currentExercise, unidad: e.target.value as Ejercicio['unidad'] })}
                            style={{
                                width: '100%',
                                padding: '0.75rem 1rem',
                                borderRadius: 'var(--radius-md)',
                                border: '1px solid var(--border)',
                                backgroundColor: 'var(--surface)',
                                color: 'var(--text)',
                                fontSize: '1rem',
                                outline: 'none'
                            }}
                        >
                            <option value="reps">Repeticiones</option>
                            <option value="minutos">Minutos</option>
                            <option value="km">Kilómetros</option>
                        </select>
                    </div>


                    <label style={{display:'grid',gap:4,marginBottom:16}}>Músculo principal
                        <select style={filterStyle} value={currentExercise.musculo_principal || ''} onChange={e=>setCurrentExercise({...currentExercise,musculo_principal:e.target.value})}><option value="">Sin especificar</option>{optionsOf([...MUSCLES,currentExercise.musculo_principal]).map(value=><option key={value}>{value}</option>)}</select>
                    </label>
                    <MultiOptions label="Músculos secundarios" options={MUSCLES} values={currentExercise.musculos_secundarios || []} onChange={values=>setCurrentExercise({...currentExercise,musculos_secundarios:values})}/>
                    <MultiOptions label="Equipamiento" options={EQUIPMENT} values={currentExercise.equipamiento || []} onChange={values=>setCurrentExercise({...currentExercise,equipamiento:values})}/>
                    <div style={{display:'grid',gridTemplateColumns:'1fr 1fr',gap:12,marginBottom:16}}>
                        <Filter label="Nivel" emptyLabel="Sin especificar" value={currentExercise.nivel || ''} options={LEVELS} onChange={value=>setCurrentExercise({...currentExercise,nivel:value})}/>
                        <Filter label="Movimiento" emptyLabel="Sin especificar" value={currentExercise.tipo_movimiento || ''} options={MOVEMENTS} onChange={value=>setCurrentExercise({...currentExercise,tipo_movimiento:value})}/>
                    </div>
                    <label style={{display:'grid',gap:6,marginBottom:16}}>Consejos de técnica (uno por línea)
                        <textarea style={filterStyle} rows={4} maxLength={3500} value={currentExercise.consejos || ''} onChange={e=>setCurrentExercise({...currentExercise,consejos:e.target.value})}/>
                    </label>
                    {mediaConfig?.enabled && <div style={{ display: 'grid', gap: 12, marginBottom: 16 }}>
                        <p style={{ fontSize: '0.85rem', margin: 0 }}>Puedes subir archivos para el catálogo público. Usa únicamente medios que tengas permiso para publicar.</p>
                        {(['imagen', 'video'] as const).map(field => {
                            const max = field === 'imagen' ? mediaConfig.image_limit : mediaConfig.video_limit;
                            return <div key={field}>
                                <label htmlFor={`archivo-${field}`} style={{ fontWeight: 600, display: 'block', marginBottom: 6 }}>
                                    {field === 'imagen' ? 'Seleccionar imagen (JPG, PNG, WebP)' : 'Seleccionar vídeo (MP4)'}
                                </label>
                                <Input id={`archivo-${field}`} type="file" disabled={isSaving}
                                    accept={field === 'imagen' ? 'image/jpeg,image/png,image/webp' : 'video/mp4,.mp4'}
                                    onChange={e => {
                                        const file = e.target.files?.[0];
                                        if (file && file.size > max) {
                                            e.target.value = '';
                                            setFiles(old => ({ ...old, [field]: undefined }));
                                            setSaveError(`El archivo supera el límite de ${max / 1024 / 1024} MiB.`);
                                            return;
                                        }
                                        setSaveError('');
                                        setFiles(old => ({ ...old, [field]: file }));
                                    }} />
                                <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', margin: 0 }}>
                                    Máximo {max / 1024 / 1024} MiB. Se sube al guardar.
                                    {currentExercise[field] && !files[field] && ' Ya hay un archivo asociado.'}
                                </p>
                            </div>;
                        })}
                    </div>}
                    <details open={!mediaConfig?.enabled}>
                        <summary style={{ cursor: 'pointer', color: 'var(--text-secondary)', marginBottom: 12 }}>Archivos existentes en el catálogo (opcional)</summary>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                        <div>
                            <Input
                                label="Nombre imagen (ej. press.jpg)"
                                value={currentExercise.imagen || ''}
                                onChange={(e) => setCurrentExercise({ ...currentExercise, imagen: e.target.value })}
                                placeholder="Escribe el nombre del archivo"
                            />
                            <p style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', marginTop: '-0.75rem', marginBottom: '1rem' }}>
                                Pon el archivo en <code>public/exercises/</code>
                            </p>
                        </div>
                        <div>
                            <Input
                                label="Nombre video (ej. press.mp4)"
                                value={currentExercise.video || ''}
                                onChange={(e) => setCurrentExercise({ ...currentExercise, video: e.target.value })}
                                placeholder="Escribe el nombre del archivo"
                            />
                            <p style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', marginTop: '-0.75rem', marginBottom: '1rem' }}>
                                Pon el archivo en <code>public/exercises/</code>
                            </p>
                        </div>
                    </div>
                    </details>
                    {saveError && <p role="alert" style={{ color: 'var(--danger)', marginBottom: 12 }}>{saveError}</p>}

                    <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '1rem' }}>
                        <Button type="button" variant="ghost" disabled={isSaving} onClick={() => setIsModalOpen(false)}>
                            Cancelar
                        </Button>
                        <Button type="submit" isLoading={isSaving}>
                            Guardar Ejercicio
                        </Button>
                    </div>
                </form>
            </Modal>
        </Layout>
    );
};

export default Exercises;
