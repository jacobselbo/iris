const API_BASE_URL = CONFIG.API_BASE;

let mediaStream;
let audioContext;
let processor;
let awake = false;
let paused = false;
let lastMessage = "";
let clientReceived = false;
const MIN_SPEECH_RMS = 0.02;

chrome.runtime.onMessage.addListener(async (msg) => {
  if (msg.type === "TOGGLE_STREAM") {
    await toggleAudioStream();
  }
});

async function toggleAudioStream() {
  if (mediaStream) {
    await stopAudioStream();
  } else {
    await startAudioStream();
  }
}

async function stopAudioStream() {
  if (processor) {
    processor.disconnect();
    processor = null;
  }
  if (audioContext) {
    await audioContext.close();
    audioContext = null;
  }
  if (mediaStream) {
    mediaStream.getTracks().forEach(track => track.stop());
    mediaStream = null;
  }
}

async function startAudioStream() {
  try {
    mediaStream = await navigator.mediaDevices.getUserMedia({ 
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
        sampleRate: 44100
      }
    });
    audioContext = new AudioContext();
    const source = audioContext.createMediaStreamSource(mediaStream);

    // ScriptProcessor for capturing small chunks
    processor = audioContext.createScriptProcessor(4096, 1, 1);
    source.connect(processor);
    processor.connect(audioContext.destination);

    let audioBufferQueue = [];
    let lastSentTime = Date.now();
    const ASLEEP_CHUNK_MS = 1200;
    const AWAKE_CHUNK_MS = 2000;

    processor.onaudioprocess = async (e) => {
        const inputData = e.inputBuffer.getChannelData(0);
        audioBufferQueue.push(Float32Array.from(inputData));

        const now = Date.now();
        if (now - lastSentTime >= (awake ? AWAKE_CHUNK_MS : ASLEEP_CHUNK_MS)) {
            const merged = mergeFloat32Arrays(audioBufferQueue);
            if (!awake)
              audioBufferQueue = [];
            lastSentTime = now;

            if (!isSpeechLoudEnough(merged)) {
              audioBufferQueue = [];

              if (awake) {
                if (lastMessage === transcript && !paused) {
                  paused = true
                } else if (paused) {
                  chrome.runtime.sendMessage({ type: "CMD_PROCESS", txt: transcript });
                  asleepen();
                }
              }

              return;
            }

            const audioBlob = float32ToWaveBlob(merged, audioContext.sampleRate);

            // send asynchronously without blocking onaudioprocess
            processWakeCommand(audioBlob)
            .then(([detected, transcript]) => {
                console.log(`🎧 Wake word check: detected=${detected}, transcript="${transcript}", awake="${awake}"`);
                if (awake) {
                  if (!clientReceived) {
                    console.log("💀 Killing due to no client response");
                    chrome.runtime.sendMessage({ type: "KILL" })
                    asleepen();
                  } else if (lastMessage !== transcript) {
                    chrome.runtime.sendMessage({ type: "COMMAND_CHUNK", txt: transcript });
                    clientReceived = false;
                    paused = false;
                    lastMessage = transcript;
                  } else if (!paused) {
                    paused = true;
                  } else if (paused) {
                    console.log("💤 Sleep detected due to repeated message");
                    chrome.runtime.sendMessage({ type: "CMD_PROCESS", txt: transcript });
                    asleepen();
                  }
                } else if (detected) {
                  chrome.runtime.sendMessage({ type: "WAKE_DETECTED" });
                  awaken();
                }
            })
            .catch(err => console.error("Wake word processing error:", err));
        }
    };

    console.log("🎙️ Audio streaming started");
  } catch (err) {
    console.error("Audio stream error:", err);
  }
}

// Helper to merge Float32Array chunks
function mergeFloat32Arrays(chunks) {
  const totalLength = chunks.reduce((sum, arr) => sum + arr.length, 0);
  const result = new Float32Array(totalLength);
  let offset = 0;
  for (const arr of chunks) {
    result.set(arr, offset);
    offset += arr.length;
  }
  return result;
}

function isSpeechLoudEnough(samples) {
  let sum = 0;
  for (let i = 0; i < samples.length; i++) {
    const value = samples[i];
    sum += value * value;
  }

  const rms = Math.sqrt(sum / samples.length);

  console.log(`🔊 RMS: ${rms.toFixed(4)} (threshold: ${MIN_SPEECH_RMS})`);
  return rms >= MIN_SPEECH_RMS;
}

// Convert Float32Array to WAV blob for server processing
function float32ToWaveBlob(float32Array, sampleRate) {
  const bufferLength = float32Array.length;
  const buffer = new ArrayBuffer(44 + bufferLength * 2);
  const view = new DataView(buffer);

  // RIFF chunk descriptor
  writeString(view, 0, "RIFF");
  view.setUint32(4, 36 + bufferLength * 2, true);
  writeString(view, 8, "WAVE");

  // fmt subchunk
  writeString(view, 12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true); // block align
  view.setUint16(34, 16, true); // bits per sample

  // data subchunk
  writeString(view, 36, "data");
  view.setUint32(40, bufferLength * 2, true);

  let offset = 44;
  for (let i = 0; i < bufferLength; i++, offset += 2) {
    let s = Math.max(-1, Math.min(1, float32Array[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }

  return new Blob([view], { type: "audio/wav" });
}

function writeString(view, offset, string) {
  for (let i = 0; i < string.length; i++) {
    view.setUint8(offset + i, string.charCodeAt(i));
  }
}

async function blobToBase64(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => {
      // Remove the data URL prefix (e.g., "data:audio/webm;base64,")
      const base64 = reader.result.split(',')[1];
      resolve(base64);
    };
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
}

/**
 * Step 1: Transcribe audio using STT Lambda (Whisper API)
 */
async function transcribeAudio(audioBlob) {
  
  try {
    const audioBase64 = await blobToBase64(audioBlob);
    
    // Call STT Lambda
    const response = await fetch(API_BASE_URL + CONFIG.ENDPOINTS.STT_TRANSCRIBE, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({ 
        audio: audioBase64 
      })
    });
    
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.error || `STT API error: ${response.status}`);
    }
    
    const data = await response.json();
    
    if (!data.success) {
      throw new Error(data.error || 'STT failed');
    }
    
    const transcript = data.text.trim();
    console.log(`✅ Transcription: "${transcript}"`);
    
    return transcript;
    
  } catch (error) {
    console.error('❌ Transcription failed:', error);
    throw new Error(`Failed to transcribe audio: ${error.message}`);
  }
}

async function processWakeCommand(audioBlob) {
    try {
        const transcript = await transcribeAudio(audioBlob);
        // Simple wake word detection (can be improved with more complex logic)
        const wakeWords = ["iris"];
        const detected = wakeWords.some(wakeWord => transcript.toLowerCase().includes(wakeWord));
        return [detected, transcript];
    } catch (err) {
        console.error("Error processing wake command:", err);
        return false;
    }
}

function awaken() {
  awake = true;
  paused = false;
  clientReceived = true;
  audioBufferQueue = [];
}

function asleepen() {
  awake = false;
  paused = false;
  audioBufferQueue = [];
  lastMessage = "";
}

chrome.runtime.onMessage.addListener(async (msg) => {
  if (msg.type == "WAKE_DETECTED") {
    awaken();
  } else if (msg.type == "CMD_PROCESS" || msg.type == "KILL") {
    asleepen();
  } else if (msg.type == "CHUNK_RECEIVED") {
    clientReceived = true;
  }
});
