from pathlib import Path
import subprocess


PROJECT_ROOT = Path(__file__).resolve().parents[2]

PIPER_MODEL = PROJECT_ROOT / "en_US-lessac-medium.onnx"
PIPER_CONFIG = PROJECT_ROOT / "en_US-lessac-medium.onnx.json"


def _prepare_text_for_piper(text: str) -> str:
    """
    Prepare text specifically for Piper TTS.

    The application may use Unicode characters such as the Indian
    Rupee symbol (₹). Windows subprocess input can use a legacy
    code page such as cp1252, and Piper's English voice may also
    not pronounce currency symbols reliably.

    Convert only known problematic symbols here. The original
    application response is not modified.
    """
    return text.replace("₹", "INR ")


def text_to_speech(text: str, output_path: str | Path) -> Path:
    """
    Convert text into a WAV file using Piper TTS.

    Args:
        text: Text that should be spoken.
        output_path: Destination WAV file path.

    Returns:
        Path to the generated WAV file.

    Raises:
        ValueError: If text is empty.
        FileNotFoundError: If the Piper model/config is missing.
        RuntimeError: If Piper fails to generate the audio.
    """

    text = text.strip()

    if not text:
        raise ValueError("Text cannot be empty.")

    if not PIPER_MODEL.exists():
        raise FileNotFoundError(
            f"Piper model not found: {PIPER_MODEL}"
        )

    if not PIPER_CONFIG.exists():
        raise FileNotFoundError(
            f"Piper model config not found: {PIPER_CONFIG}"
        )

    output_path = Path(output_path)

    if not output_path.is_absolute():
        output_path = PROJECT_ROOT / output_path

    output_path.parent.mkdir(parents=True, exist_ok=True)

    piper_text = _prepare_text_for_piper(text)

    command = [
        "piper",
        "--model",
        str(PIPER_MODEL),
        "--output_file",
        str(output_path),
    ]

    try:
        result = subprocess.run(
            command,
            input=piper_text.encode("utf-8"),
            text=False,
            capture_output=True,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "Piper executable was not found. "
            "Make sure Piper is installed and available on PATH."
        ) from exc
    except OSError as exc:
        raise RuntimeError(
            f"Unable to start Piper TTS: {exc}"
        ) from exc

    stdout = result.stdout.decode(
        "utf-8",
        errors="replace",
    )

    stderr = result.stderr.decode(
        "utf-8",
        errors="replace",
    )

    if result.returncode != 0:
        raise RuntimeError(
            "Piper TTS failed.\n"
            f"stdout: {stdout}\n"
            f"stderr: {stderr}"
        )

    if not output_path.exists():
        raise RuntimeError(
            "Piper completed but the output file was not created: "
            f"{output_path}"
        )

    return output_path