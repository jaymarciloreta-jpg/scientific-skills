import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace

scripts = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(scripts))
from review_cuts import prepare, finalize
from common import probe_basics


class ReviewTest(unittest.TestCase):
    def test_long_cut_with_protection(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'recording.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
                            'color=black:s=160x90:r=25:d=17', str(source)], check=True)
            manifest = root / 'manifest.csv'
            subprocess.run([sys.executable, scripts / 'align_chunks.py', root,
                            '-o', manifest], check=True)
            with manifest.open() as f:
                clip = next(csv.DictReader(f))['file']
            protect = root / 'protect.json'
            protect.write_text(json.dumps([dict(file=clip, start=6, end=9)]))
            prepare(SimpleNamespace(manifest=manifest, protect=protect,
                                    profile='conservative', outdir=root))
            self.assertGreaterEqual(probe_basics(root / 'previews/cut-00001.mp4')['duration'], 17)
            self.assertNotIn(str(source), (root / 'review.html').read_text())
            path = root / 'session.json'
            session = json.loads(path.read_text())
            decisions = root / 'decisions.json'
            decisions.write_text(json.dumps(dict(session_id=session['session_id'],
                decisions=[dict(id='cut-00001', action='remove', start=1, end=15)])))
            args = SimpleNamespace(session=path, decisions=decisions, outdir=root)
            finalize(args)
            audit = json.loads((root / 'review_audit.json').read_text())
            self.assertEqual(audit['kept_duration'], 6)
            self.assertEqual(audit['removed_intervals'], [
                dict(file=clip, start=1, end=6), dict(file=clip, start=9, end=15)])
            session['protected'] = []
            path.write_text(json.dumps(session))
            with self.assertRaisesRegex(ValueError, 'modified'):
                finalize(args)
