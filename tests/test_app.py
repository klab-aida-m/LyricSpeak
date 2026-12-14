import io
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import app


class AppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f'http://127.0.0.1:{cls.server.server_port}'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def post(self, path, data, headers=None):
        return urlopen(Request(self.base + path, json.dumps(data).encode(), headers=headers or {}))

    def test_conversation_becomes_editable_lyrics(self):
        with self.post('/api/lyrics', {'conversation': 'A：今日は疲れた。\nB：明日は休もう！'}) as response:
            lyrics = json.load(response)['lyrics']
        self.assertIn('今日は疲れた', lyrics)
        self.assertIn('明日は休もう', lyrics)
        self.assertIn('[Chorus]', lyrics)
        self.assertNotIn('A：', lyrics)
        self.assertTrue(lyrics.startswith('Yo!Yo!\n'))
        self.assertIn('感情\n', lyrics)
        self.assertIn('残響\n', lyrics)

    def test_single_line_gets_a_complete_rhyming_couplet(self):
        lyrics = app.draft_lyrics('明日は夢に向かって挑戦しよう。')
        self.assertTrue(lyrics.startswith('Yo!Yo!\n'))
        verse = lyrics.split('[Verse]\n', 1)[1].split('\n\n', 1)[0].splitlines()
        self.assertEqual(len(verse), 2)
        self.assertIn('明日は夢に向かって挑戦しよう', verse[0])
        self.assertTrue(verse[0].endswith('期待'))
        self.assertTrue(verse[1].endswith('未来'))

    def test_rhyming_draft_respects_generation_size_limit(self):
        with self.assertRaisesRegex(ValueError, '会話を短く'):
            app.draft_lyrics('あ。' * 4000)

    def test_empty_input_is_rejected(self):
        with self.assertRaises(HTTPError) as caught:
            self.post('/api/lyrics', {'conversation': ' '})
        self.assertEqual(caught.exception.code, 400)
        caught.exception.close()

    def test_generation_sends_edited_lyrics_to_ace(self):
        with patch.object(app, 'ace_request', return_value=io.BytesIO(b'{"id":"test-song","status":"queued"}')) as upstream:
            with self.post('/api/generate', {'lyrics': '[Verse]\n自分の言葉', 'duration': 30, 'bpm': 92}) as result:
                self.assertEqual(json.load(result)['id'], 'test-song')
        path, payload = upstream.call_args.args
        self.assertEqual(path, '/api/sessions')
        self.assertEqual(payload['lyrics'], '[Verse]\n自分の言葉')
        self.assertEqual(payload['max_duration'], 30)

    def test_invalid_options_never_reach_ace(self):
        with patch.object(app, 'ace_request') as upstream:
            with self.assertRaises(HTTPError) as caught:
                self.post('/api/generate', {'lyrics': 'hello', 'bpm': 999})
            self.assertEqual(caught.exception.code, 400)
            caught.exception.close()
            upstream.assert_not_called()

    def test_cross_origin_write_is_rejected(self):
        with self.assertRaises(HTTPError) as caught:
            self.post('/api/lyrics', {'conversation': 'hello'}, {'Origin': 'https://example.com'})
        self.assertEqual(caught.exception.code, 403)
        caught.exception.close()

    def test_audio_proxy(self):
        with patch.object(app, 'ace_request', return_value=io.BytesIO(b'fLaC-test')):
            with urlopen(self.base + '/api/sessions/test-song/flac') as result:
                self.assertEqual(result.headers['Content-Type'], 'audio/flac')
                self.assertEqual(result.read(), b'fLaC-test')

    def test_api_creates_rap_directly_from_conversation(self):
        with patch.object(app, 'ace_request', return_value=io.BytesIO(b'{"id":"rap-123","status":"queued"}')) as upstream:
            with self.post('/api/rap', {'conversation': '明日は夢に向かって挑戦しよう。'}) as response:
                self.assertEqual(response.status, 202)
                song = json.load(response)
        self.assertTrue(song['lyrics'].startswith('Yo!Yo!\n'))
        self.assertIn('期待', song['lyrics'])
        self.assertEqual(song['status_url'], '/api/sessions/rap-123')
        self.assertEqual(song['audio_url'], '/api/sessions/rap-123/flac')
        self.assertEqual(upstream.call_args.args[1]['lyrics'], song['lyrics'])

    def test_api_preserves_edited_lyrics(self):
        with patch.object(app, 'ace_request', return_value=io.BytesIO(b'{"id":"edited","status":"running"}')):
            with self.post('/api/rap', {'lyrics': 'Yo!Yo!\n編集した歌詞'}) as response:
                self.assertEqual(json.load(response)['lyrics'], 'Yo!Yo!\n編集した歌詞')

    def test_api_rejects_ambiguous_input_and_invalid_types(self):
        for data in ({}, {'conversation': 'hello', 'lyrics': 'world'},
                     {'conversation': 'hello', 'style': []},
                     {'conversation': 'hello', 'bpm': 92.5},
                     {'conversation': 'hello', 'duration': True}):
            with self.subTest(data=data), patch.object(app, 'ace_request') as upstream:
                with self.assertRaises(HTTPError) as caught:
                    self.post('/api/rap', data)
                self.assertEqual(caught.exception.code, 400)
                caught.exception.close()
                upstream.assert_not_called()

    def test_api_preserves_upstream_not_ready_error(self):
        error = HTTPError('http://ace/api/sessions', 503, 'warming', {}, io.BytesIO(b'warming'))
        with patch.object(app, 'ace_request', side_effect=error):
            with self.assertRaises(HTTPError) as caught:
                self.post('/api/rap', {'conversation': 'hello'})
            with caught.exception as response:
                self.assertEqual(response.code, 503)
                self.assertEqual(json.load(response)['upstream_status'], 503)

    def test_api_preserves_unknown_session_error(self):
        error = HTTPError('http://ace/api/sessions/missing', 404, 'missing', {}, io.BytesIO(b'missing'))
        with patch.object(app, 'ace_request', side_effect=error):
            with self.assertRaises(HTTPError) as caught:
                urlopen(self.base + '/api/sessions/missing')
            with caught.exception as response:
                self.assertEqual(response.code, 404)

    def test_openapi_is_available(self):
        with urlopen(self.base + '/openapi.json') as response:
            spec = json.load(response)
        self.assertIn('/api/rap', spec['paths'])
        self.assertIn('202', spec['paths']['/api/rap']['post']['responses'])

    def test_style_defaults_and_explicit_fast_tempo(self):
        with patch.object(app, 'ace_request', return_value=io.BytesIO(b'{"id":"fast","status":"queued"}')) as upstream:
            with self.post('/api/rap', {'lyrics': 'Yo!Yo!\n走り出そう', 'style': 'dnb'}) as response:
                self.assertEqual(response.status, 202)
        self.assertEqual(upstream.call_args.args[1]['bpm'], 174)
        self.assertIn('breakbeats', upstream.call_args.args[1]['caption'])
        payload = app.generation_payload({'lyrics': 'Yo!Yo!', 'style': 'speedrap', 'bpm': 200})
        self.assertEqual(payload['bpm'], 200)
        with self.assertRaises(ValueError):
            app.generation_payload({'lyrics': 'Yo!Yo!', 'bpm': 201})

    def test_voice_selection_reaches_ace_caption(self):
        for voice, phrase in (('male', 'male lead rap vocals'),
                              ('female', 'female lead rap vocals'),
                              ('neutral', 'androgynous lead rap vocals')):
            with self.subTest(voice=voice), patch.object(app, 'ace_request', return_value=io.BytesIO(b'{"id":"voice-test","status":"queued"}')) as upstream:
                with self.post('/api/rap', {'conversation': '明日は頑張ろう。', 'voice': voice}) as response:
                    self.assertEqual(response.status, 202)
                self.assertIn(phrase, upstream.call_args.args[1]['caption'])
        default = app.generation_payload({'lyrics': 'Yo!Yo!', 'style': 'boombap'})
        self.assertEqual(default, app.generation_payload({'lyrics': 'Yo!Yo!', 'style': 'boombap', 'voice': 'auto'}))

    def test_invalid_voice_is_rejected_before_generation(self):
        for voice in ('unknown', [], None):
            with self.subTest(voice=voice), patch.object(app, 'ace_request') as upstream:
                with self.assertRaises(HTTPError) as caught:
                    self.post('/api/generate', {'lyrics': 'Yo!Yo!', 'voice': voice})
                self.assertEqual(caught.exception.code, 400)
                caught.exception.close()
                upstream.assert_not_called()

    def test_styles_catalog_matches_openapi(self):
        with urlopen(self.base + '/api/styles') as response:
            catalog = json.load(response)
        with urlopen(self.base + '/openapi.json') as response:
            spec = json.load(response)
        enum = spec['components']['schemas']['GenerationSettings']['properties']['style']['enum']
        self.assertEqual({p['id'] for p in catalog['styles']}, set(enum))
        for style in catalog['styles']:
            if style['id'] == 'auto':
                self.assertIsNone(style['default_bpm'])
                continue
            with self.subTest(style=style['id']):
                payload = app.generation_payload({'lyrics': 'Yo!Yo!', 'style': style['id']})
                self.assertEqual(payload['bpm'], style['default_bpm'])
        self.assertEqual(catalog['bpm_max'], 200)

    def test_auto_style_is_default_and_uses_selected_tempo(self):
        for request in ({'lyrics': 'Yo!Yo!'}, {'lyrics': 'Yo!Yo!', 'style': 'auto'}):
            with self.subTest(request=request), patch.object(app.random, 'choice', return_value='dnb') as choose:
                with patch.object(app, 'ace_request', return_value=io.BytesIO(b'{"id":"auto-song","status":"queued"}')) as upstream:
                    with self.post('/api/rap', request) as response:
                        song = json.load(response)
            self.assertEqual(song['selected_style'], 'dnb')
            self.assertEqual(song['selected_bpm'], 174)
            self.assertEqual(upstream.call_args.args[1]['bpm'], 174)
            self.assertNotIn('auto', choose.call_args.args[0])

    def test_auto_style_preserves_explicit_bpm_in_browser_endpoint(self):
        with patch.object(app.random, 'choice', return_value='party'):
            with patch.object(app, 'ace_request', return_value=io.BytesIO(b'{"id":"auto-song","status":"running"}')) as upstream:
                with self.post('/api/generate', {'lyrics': 'Yo!Yo!', 'style': 'auto', 'bpm': 180}) as response:
                    song = json.load(response)
        self.assertEqual(song['selected_style'], 'party')
        self.assertEqual(song['selected_bpm'], 180)
        self.assertEqual(upstream.call_args.args[1]['bpm'], 180)


if __name__ == '__main__':
    unittest.main()
