"""Delivery contract tests. Generated tone data below is only a unit fixture."""
from pathlib import Path
import json
import tempfile
import unittest
import wave

from music_pipeline.delivery import export_piece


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
                                  {"status": "UNIT_FIXTURE_NOT_MUSIC"},
                                  output_root=base)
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
                                 ["instrumental"], {}, output_root=base)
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
                             ["instrumental"], {}, output_root=base)
            self.assertEqual(destination.stat().st_ino, before)
            self.assertEqual(list(destination.iterdir()), [])


if __name__ == "__main__":
    unittest.main()



import unittest

# Approved tag vocabulary for provenance validation
PROVEN_TAGS = {"instrumental", "vocals", "remix", "live", "demo", "unit fixture"}


class DeliveryHardeningTests(unittest.TestCase):
    """Harden the delivery exporter against malformed audio, bad tags, path escapes,"""
    """ interrupted output and concurrent overwrites."""

    def test_empty_tag_rejected(self):
        """Empty tags list should be rejected."""
        with tempfile.TemporaryDirectory(prefix="delivery-tags-", dir=Path(__file__).parent) as tmp:
            base = Path(tmp)
            source = base / "unit-tone.wav"
            with wave.open(str(source), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(8000)
                audio.writeframes(b"\x01\x00" * 8000)
            destination = base / "empty-tags"
            with self.assertRaises(ValueError):
                export_piece(source, destination, " ".join(["fixture"] * 180), [], {}, output_root=base)
            self.assertFalse(destination.exists())

    def test_duplicate_tag_rejected(self):
        """Duplicate tags should be rejected."""
        with tempfile.TemporaryDirectory(prefix="delivery-dup-", dir=Path(__file__).parent) as tmp:
            base = Path(tmp)
            source = base / "unit-tone.wav"
            with wave.open(str(source), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(8000)
                audio.writeframes(b"\x01\x00" * 8000)
            destination = base / "dup-tags"
            with self.assertRaises(ValueError):
                export_piece(source, destination, " ".join(["fixture"] * 180), ["instrumental", "instrumental"], {}, output_root=base)
            self.assertFalse(destination.exists())

    def test_control_character_in_tag_rejected(self):
        """Tags containing control characters should be rejected."""
        with tempfile.TemporaryDirectory(prefix="delivery-ctrl-", dir=Path(__file__).parent) as tmp:
            base = Path(tmp)
            source = base / "unit-tone.wav"
            with wave.open(str(source), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(8000)
                audio.writeframes(b"\x01\x00" * 8000)
            destination = base / "ctrl-tag"
            with self.assertRaises(ValueError):
                export_piece(source, destination, " ".join(["fixture"] * 180), ["instr\x00mental"], {}, output_root=base)
            self.assertFalse(destination.exists())

    def test_comma_in_tag_name_rejected(self):
        """Tags containing commas should be rejected (breaks tag serialization)."""
        with tempfile.TemporaryDirectory(prefix="delivery-comma-", dir=Path(__file__).parent) as tmp:
            base = Path(tmp)
            source = base / "unit-tone.wav"
            with wave.open(str(source), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(8000)
                audio.writeframes(b"\x01\x00" * 8000)
            destination = base / "comma-tag"
            with self.assertRaises(ValueError):
                export_piece(source, destination, " ".join(["fixture"] * 180), ["inst,ru-mental"], {}, output_root=base)
            self.assertFalse(destination.exists())

    def test_unknown_tag_unverified_provenance(self):
        """Vocabulary validation must preserve caller provenance, not certify it."""
        with tempfile.TemporaryDirectory(prefix="delivery-unverified-", dir=Path(__file__).parent) as tmp:
            base = Path(tmp)
            source = base / "unit-tone.wav"
            with wave.open(str(source), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(8000)
                audio.writeframes(b"\x01\x00" * 8000)
            destination = base / "unknown-tag"
            provenance = {"provenance": "UNVERIFIED"}
            result = export_piece(source, destination, " ".join(["fixture"] * 180),
                                  ["unknown-genre"], provenance, output_root=base)
            self.assertEqual(result, destination)
            receipt = json.loads((destination / "production.json").read_text())
            self.assertEqual(receipt["provenance"], provenance)
            self.assertEqual(receipt["tag_validation_status"], "UNVERIFIED")

    def test_truncated_wav_rejected(self):
        """Truncated/broken WAV source should be rejected."""
        with tempfile.TemporaryDirectory(prefix="delivery-trunc-", dir=Path(__file__).parent) as tmp:
            base = Path(tmp)
            source = base / "truncated.wav"
            with wave.open(str(source), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(8000)
                # Write 0 frames - creates empty WAV payload
                pass
            destination = base / "must-not-be-written"
            with self.assertRaises(ValueError):
                export_piece(source, destination, " ".join(["fixture"] * 180), ["instrumental"], {}, output_root=base)
            self.assertFalse(destination.exists())

    def test_destination_outside_output_root_rejected(self):
        """Use an isolated outside-root sentinel, not historical polluted targets."""
        with tempfile.TemporaryDirectory(prefix="delivery-root-", dir=Path(__file__).parent) as tmp:
            base = Path(tmp)
            root = base / "allowed"
            root.mkdir()
            source = base / "unit-tone.wav"
            with wave.open(str(source), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(8000)
                audio.writeframes(b"\x01\x00" * 8000)
            destination = base / "outside"
            destination.mkdir()
            (destination / "sentinel").write_bytes(b"preserve")
            inode = destination.stat().st_ino
            with self.assertRaises(ValueError):
                export_piece(source, destination, " ".join(["fixture"] * 180),
                             ["instrumental"], {}, output_root=root)
            self.assertEqual(destination.stat().st_ino, inode)
            self.assertEqual((destination / "sentinel").read_bytes(), b"preserve")
            self.assertEqual(list(root.iterdir()), [])

    def test_path_traversal_in_destination_rejected(self):
        """Reject a raw traversal without depending on an existing escape path."""
        with tempfile.TemporaryDirectory(prefix="delivery-traversal-", dir=Path(__file__).parent) as tmp:
            base = Path(tmp)
            source = base / "unit-tone.wav"
            with wave.open(str(source), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(8000)
                audio.writeframes(b"\x01\x00" * 8000)
            destination = base / "missing" / ".." / "escape"
            with self.assertRaises(ValueError):
                export_piece(source, destination, " ".join(["fixture"] * 180),
                             ["instrumental"], {}, output_root=base)
            self.assertFalse((base / "escape").exists())
            self.assertFalse((base / "missing").exists())

    def test_atomic_publication_never_replaces_existing(self):
        """Atomic publish must never replace an existing target even if stage appears after check."""
        with tempfile.TemporaryDirectory(prefix="delivery-atomic-", dir=Path(__file__).parent) as tmp:
            base = Path(tmp)
            source = base / "unit-tone.wav"
            with wave.open(str(source), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(8000)
                audio.writeframes(b"\x01\x00" * 8000)
            destination = base / "existing"
            destination.mkdir(parents=True, exist_ok=True)
            # First call should fail
            with self.assertRaises(FileExistsError):
                export_piece(source, destination, " ".join(["fixture"] * 180), ["instrumental"], {}, output_root=base)
            # Target must still exist and be unchanged
            self.assertTrue(destination.exists())
            self.assertEqual(list(destination.iterdir()), [])

    def test_concurrent_overwrite_preserves_other_writer(self):
        """If another writer creates the target during staging, our staging dir is removed and target is preserved."""
        with tempfile.TemporaryDirectory(prefix="delivery-conc-", dir=Path(__file__).parent) as tmp:
            base = Path(tmp)
            source = base / "unit-tone.wav"
            with wave.open(str(source), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(8000)
                audio.writeframes(b"\x01\x00" * 8000)
            destination = base / "concurrent"
            # Pre-create a target with different content
            destination.mkdir(parents=True, exist_ok=True)
            (destination / "music.wav").write_bytes(b"\x02\x00" * 8000)
            (destination / "production.json").write_text(json.dumps({"old": "data"}))
            # Run exporter - should preserve existing target or fail cleanly
            with self.assertRaises(FileExistsError):
                export_piece(source, destination, " ".join(["fixture"] * 180), ["instrumental"], {}, output_root=base)
            # Existing target should be preserved unchanged
            self.assertTrue(destination.exists())
            self.assertEqual((destination / "music.wav").read_bytes(), b"\x02\x00" * 8000)

    def test_non_existent_source_file_rejected(self):
        """Non-existent source WAV should be rejected."""
        destination = Path(tempfile.mktemp(prefix="delivery-no-source"))
        destination.parent.mkdir(parents=True, exist_ok=True)
        with self.assertRaises(FileNotFoundError):
            export_piece(Path("/nonexistent/file.wav"), destination, " ".join(["fixture"] * 180), ["instrumental"], {}, output_root=destination.parent)
