/** Pure client/Node 16 kHz mono 16-bit PCM WAV encoder for universal cross-browser ASR compatibility. */

export const TARGET_ASR_SAMPLE_RATE = 16000;

/** Downsample arbitrary mono Float32 PCM (e.g. 44.1 kHz / 48 kHz) to 16 kHz via box averaging. */
export function downsampleTo16k(samples: Float32Array, inputSampleRate: number): Float32Array {
  if (!samples.length || inputSampleRate <= 0) return new Float32Array(0);
  if (inputSampleRate === TARGET_ASR_SAMPLE_RATE) return samples;
  const ratio = inputSampleRate / TARGET_ASR_SAMPLE_RATE;
  const outLength = Math.max(1, Math.floor(samples.length / ratio));
  const out = new Float32Array(outLength);
  for (let i = 0; i < outLength; i += 1) {
    const start = Math.floor(i * ratio);
    const end = Math.min(samples.length, Math.floor((i + 1) * ratio));
    let sum = 0;
    let count = 0;
    for (let j = start; j < end; j += 1) {
      sum += samples[j];
      count += 1;
    }
    out[i] = count > 0 ? sum / count : samples[Math.min(start, samples.length - 1)];
  }
  return out;
}

/** Encode mono Float32 samples (-1..1) into a standard RIFF/WAVE 16-bit PCM Uint8Array. */
export function encodeMonoPcmWav(samples: Float32Array, sampleRate = TARGET_ASR_SAMPLE_RATE): Uint8Array<ArrayBuffer> {
  const numChannels = 1;
  const bitsPerSample = 16;
  const bytesPerSample = bitsPerSample / 8;
  const dataByteLength = samples.length * bytesPerSample;
  const buffer = new ArrayBuffer(44 + dataByteLength);
  const view = new DataView(buffer);

  const writeAscii = (offset: number, str: string) => {
    for (let i = 0; i < str.length; i += 1) {
      view.setUint8(offset + i, str.charCodeAt(i));
    }
  };

  writeAscii(0, "RIFF");
  view.setUint32(4, 36 + dataByteLength, true);
  writeAscii(8, "WAVE");
  writeAscii(12, "fmt ");
  view.setUint32(16, 16, true); // PCM fmt chunk size
  view.setUint16(20, 1, true); // PCM format
  view.setUint16(22, numChannels, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * numChannels * bytesPerSample, true); // byte rate
  view.setUint16(32, numChannels * bytesPerSample, true); // block align
  view.setUint16(34, bitsPerSample, true);
  writeAscii(36, "data");
  view.setUint32(40, dataByteLength, true);

  let offset = 44;
  for (let i = 0; i < samples.length; i += 1) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
    offset += 2;
  }

  return new Uint8Array(buffer);
}

/** Convert an array of captured Float32 PCM chunks into a 16 kHz mono WAV Blob in browser RAM. */
export function pcmChunksToWavBlob(chunks: Float32Array[], inputSampleRate: number): Blob {
  const total = chunks.reduce((sum, c) => sum + c.length, 0);
  const merged = new Float32Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    merged.set(chunk, offset);
    offset += chunk.length;
  }
  const down = downsampleTo16k(merged, inputSampleRate);
  const wav = encodeMonoPcmWav(down, TARGET_ASR_SAMPLE_RATE);
  return new Blob([wav], { type: "audio/wav" });
}
