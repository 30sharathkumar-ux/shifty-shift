/**
 * Convert recorded browser MediaRecorder Blob (often audio/webm;codecs=opus)
 * into a clean 16-bit mono PCM WAV Blob ("audio/wav") for universal Sarvam STT compatibility.
 */

function encodePcmWav(samples: Float32Array, sampleRate: number): ArrayBuffer {
  const numSamples = samples.length;
  const buffer = new ArrayBuffer(44 + numSamples * 2);
  const view = new DataView(buffer);

  const writeString = (offset: number, str: string) => {
    for (let i = 0; i < str.length; i += 1) {
      view.setUint8(offset + i, str.charCodeAt(i));
    }
  };

  writeString(0, "RIFF");
  view.setUint32(4, 36 + numSamples * 2, true);
  writeString(8, "WAVE");
  writeString(12, "fmt ");
  view.setUint32(16, 16, true); // PCM chunk size
  view.setUint16(20, 1, true); // PCM format
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeString(36, "data");
  view.setUint32(40, numSamples * 2, true);

  let offset = 44;
  for (let i = 0; i < numSamples; i += 1) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
    offset += 2;
  }
  return buffer;
}

function downsampleTo16k(channelData: Float32Array, sourceRate: number): Float32Array {
  const targetRate = 16000;
  if (sourceRate <= targetRate) {
    return channelData;
  }
  const ratio = sourceRate / targetRate;
  const newLength = Math.max(1, Math.round(channelData.length / ratio));
  const result = new Float32Array(newLength);
  let offsetResult = 0;
  let offsetBuffer = 0;
  while (offsetResult < newLength) {
    const nextOffsetBuffer = Math.min(channelData.length, Math.round((offsetResult + 1) * ratio));
    let accum = 0;
    let count = 0;
    for (let i = offsetBuffer; i < nextOffsetBuffer; i += 1) {
      accum += channelData[i];
      count += 1;
    }
    result[offsetResult] = count > 0 ? accum / count : 0;
    offsetResult += 1;
    offsetBuffer = nextOffsetBuffer;
  }
  return result;
}

export async function normalizeRecordedAudioForStt(
  chunks: Blob[],
  rawMimeType: string
): Promise<{ blob: Blob; fileName: string; mimeType: string; isSilent: boolean }> {
  const cleanMime = (rawMimeType || "audio/webm").split(";")[0].trim() || "audio/webm";
  const rawBlob = new Blob(chunks, { type: cleanMime });

  const g = globalThis as Record<string, any>;
  const AudioCtx = g.AudioContext || g.webkitAudioContext;
  if (!AudioCtx || typeof rawBlob.arrayBuffer !== "function") {
    const ext = cleanMime.includes("mp4") ? "m4a" : cleanMime.includes("ogg") ? "ogg" : "webm";
    return { blob: rawBlob, fileName: `voice.${ext}`, mimeType: cleanMime, isSilent: rawBlob.size < 400 };
  }

  let ctx: any = null;
  try {
    ctx = new AudioCtx();
    const arrayBuf = await rawBlob.arrayBuffer();
    const decoded = await ctx.decodeAudioData(arrayBuf);
    const mono = decoded.getChannelData(0);
    const targetRate = decoded.sampleRate > 16000 ? 16000 : decoded.sampleRate;
    const pcmSamples = downsampleTo16k(mono, decoded.sampleRate);

    let peak = 0;
    for (let i = 0; i < pcmSamples.length; i += 1) {
      const a = Math.abs(pcmSamples[i]);
      if (a > peak) peak = a;
    }
    const durationSec = pcmSamples.length / Math.max(1, targetRate);
    const isSilent = durationSec < 0.35 || peak < 0.008;

    // Normalize soft browser mic recordings cleanly up toward 0.65 peak for clearer Sarvam STT
    if (peak >= 0.01 && peak < 0.45) {
      const gain = Math.min(8, 0.65 / peak);
      for (let i = 0; i < pcmSamples.length; i += 1) {
        pcmSamples[i] = Math.max(-1, Math.min(1, pcmSamples[i] * gain));
      }
    }

    const wavBuf = encodePcmWav(pcmSamples, targetRate);
    return {
      blob: new Blob([wavBuf], { type: "audio/wav" }),
      fileName: "voice.wav",
      mimeType: "audio/wav",
      isSilent,
    };
  } catch {
    const ext = cleanMime.includes("mp4") ? "m4a" : cleanMime.includes("ogg") ? "ogg" : "webm";
    return { blob: rawBlob, fileName: `voice.${ext}`, mimeType: cleanMime, isSilent: rawBlob.size < 400 };
  } finally {
    try {
      ctx?.close?.();
    } catch {
      // ignore close errors
    }
  }
}
