import os
import sys
import unittest

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

class CoreLogicTests(unittest.TestCase):
    def test_yt_utils_text_clip(self):
        from yt_utils import create_text_clip_fallback
        clip = create_text_clip_fallback('Test Title Text', font_size=40)
        self.assertIsNotNone(clip)
        self.assertGreater(clip.size[0], 0)
        self.assertGreater(clip.size[1], 0)

    def test_yt_utils_js_options(self):
        from yt_utils import get_ytdlp_js_options
        opts = get_ytdlp_js_options()
        self.assertIsInstance(opts, dict)

    def test_clip_queue_and_registry(self):
        import clip_queue
        clip_queue.register_project('test1234567', 'reels', 'https://youtu.be/test1234567', 'Judul Video')
        p = clip_queue.get_project('test1234567')
        self.assertIsNotNone(p)
        assert p is not None  # narrow type for mypy
        self.assertEqual(p['url'], 'https://youtu.be/test1234567')

        clip_queue.upsert_short('test_clip.mp4', 'test1234567', 1, 'Part 1', 85, 'https://youtu.be/test1234567')
        q = clip_queue.load_queue()
        found = any(it['name'] == 'test_clip.mp4' for it in q)
        self.assertTrue(found)
        clip_queue.remove_from_queue('test_clip.mp4')

    def test_upload_tracker(self):
        import upload_tracker
        key = upload_tracker.part_key('vidTest9999', 1)
        self.assertEqual(key, 'vidTest9999_1')
        pending = upload_tracker.get_pending_targets('vidTest9999', 1, ['facebook'])
        self.assertIn('facebook', pending)
        self.assertFalse(upload_tracker.is_fully_done('vidTest9999', 1, ['facebook']))

    def test_title_and_filename_cleaners(self):
        from batch_clipper_fb import short_title, clean_for_filename, build_title_and_description, _part_file_is_corrupt
        self.assertEqual(short_title('Short title', 60), 'Short title')
        self.assertEqual(clean_for_filename('Video / Title * With : Illegal?'), 'Video_Title_With_Illegal')
        t, d = build_title_and_description('Judul Lengkap', 2, 5, 'https://youtu.be/xyz', 'Nama Channel')
        self.assertIn('Part 2', t)
        self.assertIn('Nama Channel', d)
        self.assertIn('https://youtu.be/xyz', d)

    def test_extract_video_info(self):
        from auto_upload_trigger import extract_video_info
        vid, part = extract_video_info('fbupload_7Y38_E0JvoY_3_Judul_Video.mp4')
        self.assertEqual(vid, '7Y38_E0JvoY')
        self.assertEqual(part, 3)

        vid2, part2 = extract_video_info('fbupload_S_TrwBadmTk_10_Part_Sepuluh.mp4')
        self.assertEqual(vid2, 'S_TrwBadmTk')
        self.assertEqual(part2, 10)

if __name__ == '__main__':
    unittest.main(verbosity=2)
