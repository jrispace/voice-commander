import os

MODEL_NAME = "mlx-community/whisper-tiny"

_model = None


def transcribe(audio_path):
    global _model
    if _model is None:
        import mlx_whisper
        _model = mlx_whisper.load_model(MODEL_NAME)
    result = _model.transcribe(audio_path, word_timestamps=False)
    os.unlink(audio_path)
    return result.get("text", "").strip()
