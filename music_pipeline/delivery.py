"""Plain-text music delivery. Packaging does not certify musical quality."""
from pathlib import Path
import json
import os
import shutil
import tempfile
import wave


def export_piece(source_wav, destination, description, tags, provenance):
    """Package a PCM WAV and the user's exactly named text companions."""
    source_wav, destination = Path(source_wav), Path(destination)
    if os.path.lexists(destination):
        raise FileExistsError(f"Delivery destination already exists: {destination}")
    word_count = len(description.split())
    if not 170 <= word_count <= 190:
        raise ValueError(f"Description.md must contain 170–190 words; got {word_count}")
    with wave.open(str(source_wav), "rb") as audio:
        info = {"channels": audio.getnchannels(),
                "sample_rate": audio.getframerate(),
                "bits_per_sample": audio.getsampwidth() * 8,
                "frames": audio.getnframes()}
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".music-delivery-", dir=destination.parent))
    try:
        shutil.copy2(source_wav, stage / "music.wav")
        (stage / "Description.md").write_text(description.strip() + "\n", encoding="utf-8")
        (stage / "Tags.md").write_text(", ".join(tags) + "\n", encoding="utf-8")
        receipt = {"export_status": "PACKAGED", "audition_status": "PENDING",
                   "description_word_count": len(description.split()),
                   "audio": info, "provenance": provenance}
        (stage / "production.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        os.rename(stage, destination)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    return destination
