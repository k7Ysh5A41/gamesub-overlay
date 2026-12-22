# SPDX-License-Identifier: GPL-3.0-only
"""PV-only regressions. Run with the bundled interpreter in a disposable HOME."""
import os,sys,tempfile,unittest,queue
from pathlib import Path as P
from unittest import mock
home=tempfile.TemporaryDirectory()
os.environ.update(HOME=home.name,PV_GS_TMP=home.name,SDL_VIDEODRIVER='dummy')
sys.path.insert(0,str(P(__file__).resolve().parents[1]/'tools'))
from common import *
from gamesub_overlay.config import write_enabled_manifest
from gamesub_overlay.worker import CreditWatchdog
import settings,database,components,bridge

class Cases(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(MANAGED,ignore_errors=True)
        MANAGED.mkdir(parents=True)
        SET.unlink(missing_ok=True)
        self.s=defaults()
        self.s.data_dir=str(MANAGED)
        self.s.ui_language='zh-Hans'

    def test_retry_keeps_capture_and_session(self):
        a=mock.Mock(format=(48000,8),credit=True)
        a.source=mock.Mock(blocks=queue.Queue(),recording=True)
        a.source.blocks.put('obsolete')
        e=bridge.Engine(a,None)
        e.config=self.s;e.source=a.source;e.lang='zh-Hant';e.pack=None
        e.state=bridge.HudState(self.s);e.state.police={'obsolete':True}
        e.worker=old=mock.Mock()
        old.poll_events.return_value=[dict(event='_failed',message='timeout',retry_delay=5,retry_count=1),
                                      dict(event='caption',translation='stale')]
        e.lastpoll=100
        e.tick(100)
        old.close.assert_called_once()
        self.assertEqual(e.retry,(105,1))
        self.assertFalse(e.state.has_police)
        self.assertIsNone(e.state.caption)
        self.assertEqual(e.hit,0)
        e.lastpoll=105
        with mock.patch.object(bridge,'Worker') as cls:
            cls.return_value.poll_events.return_value=[]
            e.tick(104.99);cls.assert_not_called()
            e.tick(105)
            cls.assert_called_once_with(self.s,a.source,'zh-Hant',subtitle_pack=None,
                mission_session=P(home.name)/'mission.json',credit_retries=1)
        self.assertTrue(a.source.blocks.empty())
        a.source.close.assert_not_called()
        self.assertEqual(e.restarts,1)
        e.close()
        self.assertIsNone(e.retry)

    def test_credit_delays_and_pause(self):
        self.assertEqual([CreditWatchdog(i).retry_delay for i in range(4)],[5,15,30,0])
        watch=CreditWatchdog(2)
        self.assertFalse(watch.tick(0,10))
        self.assertFalse(watch.tick(90000,10))
        for i in range(1,30):self.assertFalse(watch.tick(90000+i*100,10))
        self.assertTrue(watch.tick(93000,10))
        watch.acknowledge(94000);watch.acknowledge(154001)
        self.assertEqual(watch.retries,0)

    def test_preserve_fingerprint_revision_and_read_only_paths(self):
        m=MANAGED/'resources.json'
        doc={'version':1,'resources':[dict(id='music',database='music/tracks.sqlite',revision='local-v2',
             config=dict(mode='normal'),mission_lyrics='music/mission-lyrics.json')]}
        atomic(m,doc)
        for f in ['music/mission-lyrics.json','music/tracks.sqlite','radio/tracks.sqlite']:
            p=MANAGED/f;p.parent.mkdir(exist_ok=True);p.touch()
        database.publish()
        rows=read(m)['resources']
        self.assertEqual(rows[0]['revision'],'local-v2')
        self.assertEqual(len(rows),2)
        self.assertTrue(has_mission(MANAGED))
        before=m.read_bytes()
        path=write_enabled_manifest(self.s,dict(music=dict(language='es',resource_id='music',path=MANAGED/'languages/es/a.sqlite')))
        r=read(path)['resources'][0]
        self.assertEqual(path.parent,P(home.name))
        self.assertEqual(r['mission_lyrics'],str(MANAGED/'music/mission-lyrics.json'))
        self.assertEqual(r['config'],{'mode':'normal'})
        self.assertEqual(r['subtitles']['es'],str(MANAGED/'languages/es/a.sqlite'))
        self.assertEqual(m.read_bytes(),before)
        (MANAGED/'.updates/recognition-work').mkdir(parents=True)
        with self.assertRaises(ValueError):write_enabled_manifest(self.s)

    def test_component_selection_confirmation_and_reload(self):
        app=settings.App(mock.Mock())
        app.change(4)
        plan=dict(done=True,kind='subtitles',lang='zh-Hans',target=str(MANAGED),hud='',message='ok',
                  entries=dict(music=dict(mode='available',bytes=999,selection='a'*64)))
        atomic(database.STATUS,plan)
        app.db=mock.Mock(returncode=0)
        app.check_db()
        self.assertEqual(app.list[app.sel][0],'!apply-music')
        with mock.patch.object(app,'component') as call:
            app.event(('cmd','ok'));call.assert_not_called()
            app.event(('cmd','ok'))
            call.assert_called_once_with('apply','subtitles','music','a'*64,str(MANAGED),'zh-Hans','')
        app.s.subtitle_language='en'
        with self.assertRaises(ValueError):app.action('!apply-music')

    def test_external_library_not_changed_and_live_guard(self):
        with mock.patch.object(components.resource_client,'update_data') as update:
            self.s.data_dir=home.name
            with self.assertRaisesRegex(ValueError,'只读'):components.apply('recognition',self.s,'music','a'*64)
            self.s.data_dir=str(MANAGED)
            with lock('bridge.lock'):
                with self.assertRaisesRegex(ValueError,'退出 PV'):components.apply('subtitles',self.s,'music','a'*64)
            update.assert_not_called()

    def test_mission_and_instrumental(self):
        state=bridge.HudState(self.s)
        state.apply(dict(event='music',music=dict(audio_id='mission:01',lyrics_source='mission',title='Sample',
            instrumental=True,current_index=-1,cues=[],valid_until_us=bridge.clock_us()+1_000_000)))
        song=state.snapshot()['music']
        self.assertTrue(song['instrumental'])
        self.assertEqual(song['lyricsSource'],'mission')

if __name__=='__main__':unittest.main(verbosity=2)
