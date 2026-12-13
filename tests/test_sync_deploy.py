import tempfile, tarfile, unittest, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / 'deploy'))
import memory_sync
class SyncTests(unittest.TestCase):
 def test_snapshot_restore_and_retention(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d); (root/'workspace').mkdir(parents=True); (root/'workspace'/'x').write_text('ok')
   for _ in range(3): memory_sync.snapshot(root, keep=2)
   self.assertEqual(len(list((root/'data/backups').glob('openpawpi-*.tar.gz'))),2)
   out=Path(d)/'out'; memory_sync.restore(out, next((root/'data/backups').glob('*.tar.gz'))); self.assertEqual((out/'workspace/x').read_text(),'ok')
 def test_push_pull_and_offline(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d)/'r'; remote=Path(d)/'remote'; (root/'workspace').mkdir(parents=True); (root/'workspace/x').write_text('v')
   self.assertTrue(memory_sync.push(root,str(remote))); (root/'workspace/x').unlink(); self.assertTrue(memory_sync.pull(root,str(remote))); self.assertTrue((root/'workspace/x').exists()); self.assertFalse(memory_sync.pull(root,str(Path(d)/'missing')))
 def test_unsafe(self):
  with tempfile.TemporaryDirectory() as d:
   a=Path(d)/'bad.tar.gz';
   with tarfile.open(a,'w:gz') as t:
    f=Path(d)/'f'; f.write_text('x'); t.add(f,arcname='../bad')
   with self.assertRaises(ValueError): memory_sync.restore(Path(d)/'r',a)
 def test_smoke_dry(self):
  script=Path(__file__).resolve().parents[1]/'deploy'/'smoke_test_pi5.py'
  p=subprocess.run([sys.executable,str(script),'--dry-run'],capture_output=True,text=True); self.assertEqual(p.returncode,0); self.assertIn('[PASS]',p.stdout)
if __name__=='__main__': unittest.main()
