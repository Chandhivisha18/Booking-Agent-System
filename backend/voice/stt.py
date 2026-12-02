from pathlib import Path

from faster_whisper import WhisperModel


# ============================================================
# WHISPER CONFIGURATION
# ============================================================

MODEL_SIZE = "base"
DEVICE = "cpu"
COMPUTE_TYPE = "int8"

LANGUAGE = "en"
BEAM_SIZE = 5


# ============================================================
# WHISPER MODEL
# ============================================================

_model = None


def get_model():
    """
    Load the Whisper model once and reuse it.

    Returns:
        WhisperModel instance.
    """

    global _model

    if _model is None:
        _model = WhisperModel(
            MODEL_SIZE,
            device=DEVICE,
            compute_type=COMPUTE_TYPE,
        )

    return _model


# ============================================================
# SPEECH TO TEXT
# ============================================================

def speech_to_text(audio_path: str | Path) -> str:
    """
    Convert an audio file into text using faster-whisper.

    Args:
        audio_path: Path to the audio file.

    Returns:
        Transcribed text.

    Raises:
        FileNotFoundError:
            If the audio file does not exist.

        ValueError:
            If no speech is detected in the audio.
    """

    audio_path = Path(audio_path)

    if not audio_path.exists():
        raise FileNotFoundError(
            f"Audio file not found: {audio_path}"
        )

    model = get_model()

    segments, info = model.transcribe(
        str(audio_path),
        language=LANGUAGE,
        beam_size=BEAM_SIZE,
        vad_filter=True,
        condition_on_previous_text=False,
    )

    text = " ".join(
        segment.text.strip()
        for segment in segments
        if segment.text.strip()
    ).strip()

    if not text:
        raise ValueError(
            "No speech was detected in the audio."
        )

    # --------------------------------------------------------
    # Diagnostic output
    # --------------------------------------------------------
    print()
    print("=" * 60)
    print("WHISPER TRANSCRIPT")
    print("=" * 60)
    print(text)
    print("=" * 60)
    print(f"Detected language: {info.language}")
    print(f"Language probability: {info.language_probability:.3f}")
    print("=" * 60)
    print()

    return text