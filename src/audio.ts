export type AudioDriver = {
  audio: HTMLAudioElement;
  analyser: AnalyserNode;
  data: Uint8Array<ArrayBuffer>;
  context: AudioContext;
  play: () => Promise<void>;
  pause: () => void;
  dispose: () => void;
};

export function createAudioDriver(url: string): AudioDriver {
  const AudioContextCtor = window.AudioContext || (window as any).webkitAudioContext;
  const context = new AudioContextCtor();
  const audio = new Audio(url);
  audio.crossOrigin = 'anonymous';
  audio.loop = false;

  const source = context.createMediaElementSource(audio);
  const analyser = context.createAnalyser();
  analyser.fftSize = 512;
  analyser.smoothingTimeConstant = 0.72;
  source.connect(analyser);
  analyser.connect(context.destination);

  const data = new Uint8Array(new ArrayBuffer(analyser.frequencyBinCount));

  return {
    audio,
    analyser,
    data,
    context,
    play: async () => {
      if (context.state !== 'running') await context.resume();
      await audio.play();
    },
    pause: () => audio.pause(),
    dispose: () => {
      audio.pause();
      audio.src = '';
      context.close().catch(() => undefined);
    },
  };
}

export function readVoiceEnergy(driver: AudioDriver): number {
  driver.analyser.getByteFrequencyData(driver.data);
  const start = 2;
  const end = Math.min(80, driver.data.length);
  let sum = 0;
  for (let i = start; i < end; i += 1) sum += driver.data[i];
  const average = sum / Math.max(1, end - start);
  return Math.min(1, Math.max(0, (average - 8) / 95));
}
