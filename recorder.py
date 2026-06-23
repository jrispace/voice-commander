import sounddevice as sd
import numpy as np
import wave
import tempfile
import time

SAMPLE_RATE = 16000
SILENCE_THRESHOLD = 0.015
SILENCE_DURATION = 1.5
MIN_DURATION = 1.0
MAX_DURATION = 30
INITIAL_TIMEOUT = 10


def record_until_silence():
    recorded = []
    silent_chunks = 0
    silence_limit = int(SILENCE_DURATION * SAMPLE_RATE / 1024)
    min_chunks = int(MIN_DURATION * SAMPLE_RATE / 1024)
    max_chunks = int(MAX_DURATION * SAMPLE_RATE / 1024)
    started = False
    total_chunks = 0
    start_time = time.time()

    def callback(indata, frames, time_info, status):
        nonlocal silent_chunks, started, total_chunks
        vol = np.max(np.abs(indata))
        if vol > SILENCE_THRESHOLD:
            if not started:
                started = True
            silent_chunks = 0
        else:
            if started:
                silent_chunks += 1
        if started:
            recorded.append(indata.copy())
            total_chunks += 1

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, callback=callback, blocksize=1024):
        while True:
            sd.sleep(100)
            elapsed = time.time() - start_time
            if not started and elapsed > INITIAL_TIMEOUT:
                break
            if started:
                if total_chunks > max_chunks:
                    break
                if total_chunks > min_chunks and silent_chunks > silence_limit:
                    break
            if elapsed > MAX_DURATION + INITIAL_TIMEOUT:
                break

    if not recorded:
        return None

    audio = np.concatenate(recorded, axis=0)
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    with wave.open(tmp.name, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes((audio * 32767).astype(np.int16).tobytes())
    return tmp.name
