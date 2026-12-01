"""Delivery contract tests. Generated tone data below is only a unit fixture."""
from pathlib import Path
import json
import tempfile
import unittest
import wave

try:
    from music_pipeline.delivery import export_piece
except ImportError:
    export_piece = None


class DeliveryTests(unittest.TestCase):
    def test_exports_wav_and_exact_plain_text_filenames(self):
        self.assertTrue(callable(export_piece), "Delivery exporter is not implemented")
        with tempfile.TemporaryDirectory(prefix="delivery-unit-", dir=Path(__file__).parent) as tmp:
            base = Path(tmp)
            source = base / "unit-tone.wav"
            with wave.open(str(source), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(8000)
                audio.writeframes(b"\x01\x00" * 8000)
            description = " ".join(["fixture"] * 180)
            destination = base / "completed-piece"
            result = export_piece(source, destination, description,
                                  ["instrumental", "unit fixture"],
                                  {"status": "UNIT_FIXTURE_NOT_MUSIC"})
            self.assertEqual(result, destination)
            self.assertEqual((destination / "music.wav").read_bytes(), source.read_bytes())
            self.assertTrue((destination / "Description.md").is_file(), "Corrected Description.md filename is required")
            self.assertEqual((destination / "Description.md").read_text(), description + "\n")
            self.assertEqual(len((destination / "Description.md").read_text().split()), 180)
            self.assertEqual((destination / "Tags.md").read_text(), "instrumental, unit fixture\n")
            self.assertFalse((destination / "Discription.md").exists())
            self.assertFalse((destination / "Description.md.txt").exists())
            self.assertFalse((destination / "Tags.md.txt").exists())
            receipt = json.loads((destination / "production.json").read_text())
            self.assertEqual(receipt["description_word_count"], 180)
            self.assertEqual(receipt["audio"]["frames"], 8000)
            self.assertTrue(source.exists())

    def test_description_word_count_is_enforced_before_writing(self):
        self.assertTrue(callable(export_piece))
        for count in [0, 169, 191]:
            with self.subTest(count=count), tempfile.TemporaryDirectory(
                    prefix="delivery-invalid-", dir=Path(__file__).parent) as tmp:
                base = Path(tmp)
                source = base / "unit-tone.wav"
                with wave.open(str(source), "wb") as audio:
                    audio.setnchannels(1)
                    audio.setsampwidth(2)
                    audio.setframerate(8000)
                    audio.writeframes(b"\x01\x00" * 8000)
                destination = base / "must-not-be-written"
                with self.assertRaisesRegex(ValueError, "170.*190"):
                    export_piece(source, destination, " ".join(["fixture"] * count),
                                 ["instrumental"], {})
                self.assertFalse(destination.exists())
                self.assertEqual(list(base.glob(".music-delivery-*")), [])

    def test_existing_empty_delivery_directory_is_never_overwritten(self):
        with tempfile.TemporaryDirectory(prefix="delivery-existing-", dir=Path(__file__).parent) as tmp:
            base = Path(tmp)
            source = base / "unit-tone.wav"
            with wave.open(str(source), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(8000)
                audio.writeframes(b"\x01\x00" * 8000)
            destination = base / "existing"
            destination.mkdir()
            before = destination.stat().st_ino
            with self.assertRaises(FileExistsError):
                export_piece(source, destination, " ".join(["fixture"] * 180),
                             ["instrumental"], {})
            self.assertEqual(destination.stat().st_ino, before)
            self.assertEqual(list(destination.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
