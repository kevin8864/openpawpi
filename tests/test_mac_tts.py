import io, re, unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from brain.__main__ import play_thinking_chime, speak_local

class TTS(unittest.TestCase):
 def call(self,text,platform='darwin',which='say',err=False):
  calls=[]
  def run(*a,**kw):
   calls.append((a,kw))
   if err: raise OSError()
  with patch('brain.__main__.shutil.which',return_value=which), redirect_stdout(io.StringIO()) as out:
   ok=speak_local(text,platform,run)
  return ok,calls,out.getvalue()
 def test_chinese(self):
  ok,c,out=self.call('你好'); self.assertTrue(ok); self.assertEqual(c[0][0][0],['say','-v','Tingting','你好']); self.assertEqual(out,'你好\n')
 def test_english(self):
  ok,c,_=self.call('hello'); self.assertTrue(ok); self.assertEqual(c[0][0][0],['say','hello'])
 def test_fallback(self):
  self.assertFalse(self.call('hi','linux')[0]); self.assertFalse(self.call('hi',which=None)[0]); self.assertFalse(self.call('hi',err=True)[0])
 def test_chime(self):
  spawned=[]
  with patch('brain.__main__.shutil.which',return_value='/usr/bin/afplay'):
   ok=play_thinking_chime('darwin',spawner=lambda cmd,**kw: spawned.append(cmd))
  self.assertTrue(ok); self.assertEqual(spawned[0][0],'/usr/bin/afplay'); self.assertTrue(spawned[0][1].endswith('openpawpi_ack_chime.wav'))
 def test_docs(self):
  s=Path('docs/architecture.html').read_text(encoding='utf-8'); self.assertEqual(set(re.findall(r'^(?:      )(zh|en|ja|es|de|fr):',s,re.M)),{'zh','en','ja','es','de','fr'}); self.assertIn('5. 开放技能插件生态系统',s)
if __name__=='__main__': unittest.main()
