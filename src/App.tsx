import { Pause, Play, RotateCcw, Upload } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { AvatarStage } from './AvatarStage';
import { createAudioDriver, type AudioDriver } from './audio';
import type { FacePlacement, MeshPlacement, MouthShape } from './types';

const defaultPlacement: FacePlacement = {
  x: 0,
  y: 0.045,
  z: 0.095,
  scale: 1,
  width: 0.38,
  opacity: 0.82,
};

const defaultMeshPlacement: MeshPlacement = {
  x: 0,
  y: 1.48,
  z: 0.02,
  scale: 0.42,
  rotX: 0,
  rotY: 0,
  rotZ: 0,
  opacity: 0.82,
};

function urlFromFile(file: File | null) {
  return file ? URL.createObjectURL(file) : null;
}

export function App() {
  const [vrmFile, setVrmFile] = useState<File | null>(null);
  const [faceFile, setFaceFile] = useState<File | null>(null);
  const [audioFile, setAudioFile] = useState<File | null>(null);
  const [placement, setPlacement] = useState<FacePlacement>(defaultPlacement);
  const [driver, setDriver] = useState<AudioDriver | null>(null);
  const [playing, setPlaying] = useState(false);
  const [mouthShape, setMouthShape] = useState<MouthShape>('aa');
  const [showOverlay, setShowOverlay] = useState(false);
  const [useBakedFace, setUseBakedFace] = useState(false);
  const [showGeneratedMesh, setShowGeneratedMesh] = useState(true);
  const [useProceduralJaw, setUseProceduralJaw] = useState(true);
  const [jawGain, setJawGain] = useState(1.25);
  const [meshPlacement, setMeshPlacement] = useState<MeshPlacement>(defaultMeshPlacement);

  const vrmUploadUrl = useMemo(() => urlFromFile(vrmFile), [vrmFile]);
  const faceUploadUrl = useMemo(() => urlFromFile(faceFile), [faceFile]);
  const audioUrl = useMemo(() => urlFromFile(audioFile), [audioFile]);
  const vrmUrl = vrmUploadUrl ?? '/assets/ops.vrm';
  const faceUrl = faceUploadUrl ?? '/assets/ops_ai_agent.webp';

  useEffect(() => {
    if (!audioUrl) {
      setDriver(null);
      setPlaying(false);
      return;
    }

    const next = createAudioDriver(audioUrl);
    setDriver(next);
    setPlaying(false);
    return () => next.dispose();
  }, [audioUrl]);

  useEffect(() => {
    return () => {
      if (vrmUploadUrl) URL.revokeObjectURL(vrmUploadUrl);
      if (faceUploadUrl) URL.revokeObjectURL(faceUploadUrl);
      if (audioUrl) URL.revokeObjectURL(audioUrl);
    };
  }, [vrmUploadUrl, faceUploadUrl, audioUrl]);

  const updatePlacement = (key: keyof FacePlacement, value: number) => {
    setPlacement((current) => ({ ...current, [key]: value }));
  };

  const updateMeshPlacement = (key: keyof MeshPlacement, value: number) => {
    setMeshPlacement((current) => ({ ...current, [key]: value }));
  };

  const togglePlayback = async () => {
    if (!driver) return;
    if (playing) {
      driver.pause();
      setPlaying(false);
      return;
    }
    await driver.play();
    setPlaying(true);
  };

  return (
    <main className="app-shell">
      <section className="stage-panel">
        <AvatarStage
          vrmUrl={vrmUrl}
          faceUrl={faceUrl}
          showFaceOverlay={showOverlay}
          bakedFaceUrl="/generated/face_skin_candidate.png"
          useBakedFace={useBakedFace}
          generatedMeshUrl={useProceduralJaw ? '/generated/ops_jaw_wiggle.glb' : '/generated/ops_aligned_face_visemes.glb'}
          showGeneratedMesh={showGeneratedMesh}
          generatedMeshPlacement={meshPlacement}
          useProceduralJaw={useProceduralJaw}
          jawGain={jawGain}
          placement={placement}
          audioDriver={driver}
          mouthShape={mouthShape}
        />
      </section>

      <aside className="control-panel">
        <div className="brand-block">
          <h1>MS Avatar</h1>
          <p>VRM face fitting and audio-driven mouth motion.</p>
        </div>

        <div className="field-stack">
          <label className="file-field">
            <Upload size={16} />
            <span>{vrmFile ? vrmFile.name : 'Using ops.vrm'}</span>
            <input
              type="file"
              accept=".vrm,model/gltf-binary"
              onChange={(event) => setVrmFile(event.target.files?.[0] ?? null)}
            />
          </label>

          <label className="file-field">
            <Upload size={16} />
            <span>{faceFile ? faceFile.name : 'Load face image'}</span>
            <input
              type="file"
              accept="image/png,image/jpeg,image/webp"
              onChange={(event) => setFaceFile(event.target.files?.[0] ?? null)}
            />
          </label>

          <label className="file-field">
            <Upload size={16} />
            <span>{audioFile ? audioFile.name : 'Load voice audio'}</span>
            <input
              type="file"
              accept="audio/*"
              onChange={(event) => setAudioFile(event.target.files?.[0] ?? null)}
            />
          </label>
        </div>

        <div className="transport">
          <button className="icon-button primary" onClick={togglePlayback} disabled={!driver} title="Play or pause audio">
            {playing ? <Pause size={18} /> : <Play size={18} />}
          </button>
          <button
            className="icon-button"
            onClick={() => {
              setPlacement(defaultPlacement);
              setMeshPlacement(defaultMeshPlacement);
              setMouthShape('aa');
              setUseProceduralJaw(true);
              setJawGain(1.25);
            }}
            title="Reset face placement"
          >
            <RotateCcw size={18} />
          </button>
        </div>

        <div className="reference-frame">
          <img src={faceUrl} alt="Face reference" />
        </div>

        <label className="toggle-row">
          <input
            type="checkbox"
            checked={showGeneratedMesh}
            onChange={(event) => setShowGeneratedMesh(event.target.checked)}
          />
          <span>Generated face mesh</span>
        </label>

        {showGeneratedMesh ? <div className="section-title">Generated Mesh Align</div> : null}
        {showGeneratedMesh ? <div className="slider-grid">
          <label>
            X
            <input type="range" min="-0.5" max="0.5" step="0.005" value={meshPlacement.x} onChange={(event) => updateMeshPlacement('x', Number(event.target.value))} />
          </label>
          <label>
            Y
            <input type="range" min="0.6" max="2.1" step="0.005" value={meshPlacement.y} onChange={(event) => updateMeshPlacement('y', Number(event.target.value))} />
          </label>
          <label>
            Z
            <input type="range" min="-0.5" max="0.5" step="0.005" value={meshPlacement.z} onChange={(event) => updateMeshPlacement('z', Number(event.target.value))} />
          </label>
          <label>
            Scale
            <input type="range" min="0.02" max="1.4" step="0.005" value={meshPlacement.scale} onChange={(event) => updateMeshPlacement('scale', Number(event.target.value))} />
          </label>
          <label>
            Rot Y
            <input type="range" min="-3.14" max="3.14" step="0.01" value={meshPlacement.rotY} onChange={(event) => updateMeshPlacement('rotY', Number(event.target.value))} />
          </label>
          <label>
            Opacity
            <input type="range" min="0.1" max="1" step="0.01" value={meshPlacement.opacity} onChange={(event) => updateMeshPlacement('opacity', Number(event.target.value))} />
          </label>
        </div> : null}

        <label className="toggle-row">
          <input
            type="checkbox"
            checked={useProceduralJaw}
            onChange={(event) => setUseProceduralJaw(event.target.checked)}
          />
          <span>Procedural jaw wiggle</span>
        </label>

        {useProceduralJaw ? <div className="slider-grid">
          <label>
            Jaw Gain
            <input type="range" min="0" max="3" step="0.01" value={jawGain} onChange={(event) => setJawGain(Number(event.target.value))} />
          </label>
        </div> : null}

        <label className="toggle-row">
          <input
            type="checkbox"
            checked={useBakedFace}
            onChange={(event) => setUseBakedFace(event.target.checked)}
          />
          <span>Baked face texture</span>
        </label>

        <label className="toggle-row">
          <input
            type="checkbox"
            checked={showOverlay}
            onChange={(event) => setShowOverlay(event.target.checked)}
          />
          <span>Face fitting overlay</span>
        </label>

        {showOverlay ? <div className="section-title">Face Fit</div> : null}
        {showOverlay ? <div className="slider-grid">
          <label>
            X
            <input type="range" min="-0.35" max="0.35" step="0.005" value={placement.x} onChange={(event) => updatePlacement('x', Number(event.target.value))} />
          </label>
          <label>
            Y
            <input type="range" min="-0.25" max="0.35" step="0.005" value={placement.y} onChange={(event) => updatePlacement('y', Number(event.target.value))} />
          </label>
          <label>
            Z
            <input type="range" min="-0.1" max="0.28" step="0.005" value={placement.z} onChange={(event) => updatePlacement('z', Number(event.target.value))} />
          </label>
          <label>
            Width
            <input type="range" min="0.12" max="0.75" step="0.005" value={placement.width} onChange={(event) => updatePlacement('width', Number(event.target.value))} />
          </label>
          <label>
            Scale
            <input type="range" min="0.45" max="1.8" step="0.01" value={placement.scale} onChange={(event) => updatePlacement('scale', Number(event.target.value))} />
          </label>
          <label>
            Opacity
            <input type="range" min="0.2" max="1" step="0.01" value={placement.opacity} onChange={(event) => updatePlacement('opacity', Number(event.target.value))} />
          </label>
        </div> : null}

        <div className="section-title">Mouth Shape</div>
        <div className="segmented">
          {(['aa', 'ih', 'ou', 'oh', 'ee'] as MouthShape[]).map((shape) => (
            <button
              key={shape}
              className={mouthShape === shape ? 'active' : ''}
              onClick={() => setMouthShape(shape)}
            >
              {shape}
            </button>
          ))}
        </div>
      </aside>
    </main>
  );
}
