import array
import math
import warnings
import gc
from pathlib import Path
import tempfile
import unittest
import wave
from music_pipeline.delivery import export_piece

class QualificationTests(unittest.TestCase):
    def test_exact_package_is_decoded_and_tampered_metadata_is_rejected(self):
        from scripts import verify_qualification
        self.assertTrue(callable(getattr(verify_qualification,'verify_package',None)))
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp);source=root/'fixture.wav';samples=array.array('h')
            for n in range(4800):
                value=int(4000*math.sin(2*math.pi*440*n/48000));samples.extend([value,value])
            with wave.open(str(source),'wb') as stream:
                stream.setnchannels(2);stream.setsampwidth(2);stream.setframerate(48000);stream.writeframes(samples.tobytes())
            destination=root/'package'
            export_piece(source,destination,' '.join(['fixture']*180),['test fixture'],{'tag_vocabulary':['test fixture']},output_root=root)
            with warnings.catch_warnings(record=True) as captured:
                warnings.simplefilter('always',ResourceWarning)
                report=verify_qualification.verify_package(destination,.1)
                gc.collect()
            self.assertEqual([str(item.message) for item in captured if issubclass(item.category,ResourceWarning)],[])
            self.assertTrue(report['decoded']);self.assertTrue(report['finite_samples']);self.assertEqual(report['description_words'],180)
            (destination/'Description.md').write_text(' '.join(['changed']*169))
            with self.assertRaises(ValueError):verify_qualification.verify_package(destination,.1)
