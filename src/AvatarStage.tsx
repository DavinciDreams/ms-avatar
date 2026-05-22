import { OrbitControls, Environment } from '@react-three/drei';
import { Canvas, useFrame, useLoader } from '@react-three/fiber';
import { VRM, VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import * as THREE from 'three';
import { Suspense, useEffect, useMemo, useRef, useState } from 'react';
import type { AudioDriver } from './audio';
import { readVoiceEnergy } from './audio';
import type { FacePlacement, MeshPlacement, MouthShape } from './types';

type AvatarStageProps = {
  vrmUrl: string | null;
  faceUrl: string | null;
  showFaceOverlay: boolean;
  bakedFaceUrl: string | null;
  useBakedFace: boolean;
  generatedMeshUrl: string | null;
  showGeneratedMesh: boolean;
  generatedMeshPlacement: MeshPlacement;
  useProceduralJaw: boolean;
  jawGain: number;
  placement: FacePlacement;
  audioDriver: AudioDriver | null;
  mouthShape: MouthShape;
};

class VRMLoader extends GLTFLoader {
  constructor() {
    super();
    this.register((parser) => new VRMLoaderPlugin(parser));
  }
}

function setExpression(vrm: VRM, name: string, value: number) {
  const manager = (vrm as any).expressionManager;
  if (!manager) return;
  try {
    manager.setValue(name, value);
  } catch {
    // Some VRMs do not have every expression. Missing shapes are harmless.
  }
}

function setGeneratedMorphs(scene: THREE.Object3D, activeName: string, value: number) {
  scene.traverse((object) => {
    const mesh = object as THREE.Mesh;
    if (!mesh.morphTargetInfluences || !mesh.morphTargetDictionary) return;
    for (const [name, index] of Object.entries(mesh.morphTargetDictionary)) {
      mesh.morphTargetInfluences[index] = name === activeName ? value : 0;
    }
  });
}

function clearMouth(vrm: VRM) {
  for (const shape of ['aa', 'ih', 'ou', 'oh', 'ee']) setExpression(vrm, shape, 0);
}

function FacePlane({
  faceUrl,
  placement,
  head,
}: {
  faceUrl: string;
  placement: FacePlacement;
  head: THREE.Object3D | null;
}) {
  const meshRef = useRef<THREE.Mesh>(null);
  const texture = useLoader(THREE.TextureLoader, faceUrl);
  const material = useMemo(() => {
    texture.colorSpace = THREE.SRGBColorSpace;
    return new THREE.MeshBasicMaterial({
      map: texture,
      transparent: true,
      opacity: placement.opacity,
      depthWrite: false,
      side: THREE.DoubleSide,
    });
  }, [texture]);

  useEffect(() => {
    material.opacity = placement.opacity;
  }, [material, placement.opacity]);

  const width = placement.width * placement.scale;
  const height = width * 1.22;

  useEffect(() => {
    if (!head || !meshRef.current) return;
    const mesh = meshRef.current;
    head.add(mesh);
    return () => {
      head.remove(mesh);
    };
  }, [head]);

  return (
    <mesh
      ref={meshRef}
      position={[placement.x, placement.y, placement.z]}
      rotation={[0, 0, 0]}
      material={material}
      renderOrder={10}
    >
      <planeGeometry args={[width, height]} />
    </mesh>
  );
}

function GeneratedFaceMesh({
  url,
  placement,
  mouthShape,
  audioDriver,
  useProceduralJaw,
  jawGain,
}: {
  url: string;
  placement: MeshPlacement;
  mouthShape: MouthShape;
  audioDriver: AudioDriver | null;
  useProceduralJaw: boolean;
  jawGain: number;
}) {
  const gltf = useLoader(GLTFLoader, url);

  useEffect(() => {
    gltf.scene.traverse((object) => {
      const mesh = object as THREE.Mesh;
      const materials = Array.isArray(mesh.material) ? mesh.material : mesh.material ? [mesh.material] : [];
      for (const material of materials) {
        if (!(material instanceof THREE.Material)) continue;
        material.transparent = placement.opacity < 1;
        material.opacity = placement.opacity;
        material.depthWrite = placement.opacity >= 0.85;
        material.needsUpdate = true;
      }
    });
  }, [gltf, placement.opacity]);

  useFrame(() => {
    const energy = audioDriver ? readVoiceEnergy(audioDriver) : 0;
    const activeName = useProceduralJaw ? 'jaw_wiggle' : mouthShape;
    const value = Math.min(1, energy * (useProceduralJaw ? jawGain : 1));
    setGeneratedMorphs(gltf.scene, activeName, value);
  });

  return (
    <primitive
      object={gltf.scene}
      position={[placement.x, placement.y, placement.z]}
      rotation={[placement.rotX, placement.rotY, placement.rotZ]}
      scale={placement.scale}
    />
  );
}

function AvatarModel({
  vrmUrl,
  faceUrl,
  showFaceOverlay,
  bakedFaceUrl,
  useBakedFace,
  generatedMeshUrl,
  showGeneratedMesh,
  generatedMeshPlacement,
  useProceduralJaw,
  jawGain,
  placement,
  audioDriver,
  mouthShape,
}: AvatarStageProps) {
  const gltf = useLoader(VRMLoader, vrmUrl ?? '/assets/placeholder.vrm');
  const bakedTexture = useLoader(THREE.TextureLoader, bakedFaceUrl ?? '/generated/face_skin_candidate.png');
  const vrmRef = useRef<VRM | null>(null);
  const sceneRef = useRef<THREE.Group | null>(null);
  const originalFaceMaps = useRef<Array<{ material: THREE.MeshStandardMaterial; map: THREE.Texture | null }>>([]);
  const [head, setHead] = useState<THREE.Object3D | null>(null);
  const initialized = useRef(false);

  useEffect(() => {
    if (!gltf || initialized.current) return;
    const vrm = gltf.userData.vrm as VRM | undefined;
    if (!vrm) return;

    vrmRef.current = vrm;
    sceneRef.current = gltf.scene;

    const meta = (vrm as any).meta;
    const isVRM0 = !meta?.metaVersion || meta.metaVersion === '0.0' || meta.metaVersion === '0';
    if (isVRM0) {
      try {
        VRMUtils.rotateVRM0(vrm);
      } catch {
        // Rotation normalization is best-effort for older VRM files.
      }
    }

    VRMUtils.removeUnnecessaryVertices(gltf.scene);
    const box = new THREE.Box3().setFromObject(gltf.scene);
    const height = box.max.y - box.min.y;
    const scale = 1.65 / Math.max(0.01, height);
    gltf.scene.scale.setScalar(scale);
    const scaledBox = new THREE.Box3().setFromObject(gltf.scene);
    gltf.scene.position.y = -scaledBox.min.y;

    const humanoid = (vrm as any).humanoid;
    setHead(
      humanoid?.getNormalizedBoneNode?.('head') ??
      humanoid?.getRawBoneNode?.('head') ??
      gltf.scene.getObjectByName('Head') ??
      null,
    );

    initialized.current = true;
  }, [gltf]);

  useEffect(() => {
    if (!gltf?.scene) return;
    bakedTexture.colorSpace = THREE.SRGBColorSpace;
    if (originalFaceMaps.current.length === 0) {
      gltf.scene.traverse((object) => {
        const mesh = object as THREE.Mesh;
        const materials = Array.isArray(mesh.material) ? mesh.material : mesh.material ? [mesh.material] : [];
        for (const material of materials) {
          if (!(material instanceof THREE.MeshStandardMaterial)) continue;
          if (!material.name.includes('Face_00_SKIN')) continue;
          originalFaceMaps.current.push({ material, map: material.map ?? null });
        }
      });
    }

    for (const item of originalFaceMaps.current) {
      item.material.map = useBakedFace ? bakedTexture : item.map;
      item.material.needsUpdate = true;
    }
  }, [gltf, bakedTexture, useBakedFace]);

  useFrame((_, delta) => {
    const vrm = vrmRef.current;
    if (!vrm) return;

    const energy = audioDriver ? readVoiceEnergy(audioDriver) : 0;
    clearMouth(vrm);
    setExpression(vrm, mouthShape, energy);
    setExpression(vrm, 'blink', Math.max(0, Math.sin(performance.now() / 420) - 0.985) * 55);
    try {
      (vrm as any).update(Math.min(delta, 0.1));
    } catch {
      // VRM update is optional across versions.
    }
  });

  return (
    <>
      <primitive object={gltf.scene} />
      {faceUrl && showFaceOverlay ? <FacePlane faceUrl={faceUrl} placement={placement} head={head} /> : null}
      {generatedMeshUrl && showGeneratedMesh ? (
        <GeneratedFaceMesh
          url={generatedMeshUrl}
          placement={generatedMeshPlacement}
          mouthShape={mouthShape}
          audioDriver={audioDriver}
          useProceduralJaw={useProceduralJaw}
          jawGain={jawGain}
        />
      ) : null}
    </>
  );
}

function EmptyState() {
  return (
    <group>
      <mesh position={[0, 1.15, 0]}>
        <sphereGeometry args={[0.42, 48, 48]} />
        <meshStandardMaterial color="#d9d2c5" roughness={0.65} />
      </mesh>
      <mesh position={[0, 0.38, 0]}>
        <capsuleGeometry args={[0.36, 0.8, 8, 32]} />
        <meshStandardMaterial color="#546a7b" roughness={0.55} />
      </mesh>
    </group>
  );
}

export function AvatarStage(props: AvatarStageProps) {
  return (
    <Canvas shadows camera={{ position: [0, 1.35, 2.5], fov: 32 }}>
      <color attach="background" args={['#111417']} />
      <ambientLight intensity={0.7} />
      <directionalLight position={[3, 4, 3]} intensity={2.2} castShadow />
      <directionalLight position={[-2, 2, -3]} intensity={0.9} />
      <Suspense fallback={<EmptyState />}>
        {props.vrmUrl ? <AvatarModel {...props} /> : <EmptyState />}
      </Suspense>
      <Environment preset="studio" />
      <OrbitControls
        target={[0, 1.1, 0]}
        minDistance={1.3}
        maxDistance={4.5}
        enablePan={false}
        enableDamping
      />
    </Canvas>
  );
}
