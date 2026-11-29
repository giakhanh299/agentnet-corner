import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "studio"))
import script_direction_lint as lint  # noqa: E402

BIBLE = {"characters": [
    {"id": "a_sang", "name": "A Sáng", "speech_style": "xưng con, câu ngắn", "want": "giữ nhà", "secret": "đã mở nắp quan tài"},
    {"id": "dao_si", "name": "Đạo sĩ", "speech_style": "nói ít, ẩn ý", "want": "trấn yểm", "secret": "biết người chết là ai"},
]}


def acted_scene(sid: int, act: int) -> dict:
    return {
        "id": sid, "act": act, "scene_type": "doi_thoai",
        "beat": "A Sáng tưởng bình thường → đạo sĩ trao điều cấm → cậu nghi ngờ",
        "characters_in_scene": ["dao_si", "a_sang"],
        "blocking": "Đạo sĩ đầu quan tài, A Sáng cuối quan tài",
        "action": "Đạo sĩ gõ quạt lên nắp quan tài ba tiếng",
        "dialogue": [
            {"speaker": "dao_si", "to": "a_sang", "line": "Mèo đen. Đèn dầu. Nắp áo quan.", "intent": "ra lệnh"},
            {"speaker": "a_sang", "to": "dao_si", "line": "Nghĩa là sao, thầy?", "intent": "hỏi dồn"},
        ],
        "reaction": {"who": "a_sang", "what": "nuốt khan, siết quai đèn"},
        "shot": {"size": "OTS", "angle": "eye-level", "subject": "đạo sĩ", "purpose": "nhận luật cùng A Sáng", "move": "static"},
        "continuity": {"from_prev": "bắt tiếng bước chân", "carry": "đèn dầu tay phải"},
        "voiceover": "Đạo sĩ gõ quạt lên nắp quan tài. \"Mèo đen. Đèn dầu. Nắp áo quan.\" A Sáng nuốt khan: \"Nghĩa là sao, thầy?\"",
        "motion": "The old Daoist taps his fan on the coffin lid; A Sang swallows and grips the lamp; camera: static OTS.",
    }


def good_episode() -> dict:
    scenes = [acted_scene(i, (i - 1) // 3 + 1) for i in range(1, 13)]
    scenes[0]["scene_type"] = "dan_truyen"
    for k in ("dialogue", "reaction", "blocking", "action"):
        scenes[0].pop(k, None)
    scenes[0]["voiceover"] = "Đêm mưa cuối làng, nhà họ Thẩm thắp nến trắng suốt ba đêm."
    scenes[0]["motion"] = "Rain streams off the eaves as candle flames shiver inside the house; camera: slow crane down to reveal the coffin through the doorway."
    return {"slug": "test_good", "character_bible": BIBLE, "scenes": scenes}


class ScriptDirectionLintTests(unittest.TestCase):
    def test_good_episode_passes(self):
        rep = lint.lint_episode(good_episode())
        self.assertTrue(rep["passed"], rep["issues"])
        self.assertGreaterEqual(rep["acted_ratio"], 0.6)

    def test_legacy_narrated_episode_fails(self):
        legacy = {"slug": "legacy", "character_bible": {"characters": [{"id": "a_sang"}]}, "scenes": [
            {"id": i, "act": (i - 1) // 3 + 1,
             "voiceover": "A Sáng là cháu nội nhà họ Thẩm, hai mươi sáu tuổi, cậu nói cậu nghe tiếng đồn về ba điều cấm.",
             "motion": "Slow push-in on the old Daoist"}
            for i in range(1, 13)
        ]}
        rep = lint.lint_episode(legacy)
        self.assertFalse(rep["passed"])
        codes = rep["issue_counts"]
        for code in ("REPORTED_SPEECH_WIDESPREAD", "PROFILE_DUMP_WIDESPREAD", "GENERIC_MOTION", "ACTED_RATIO_LOW"):
            self.assertIn(code, codes)

    def test_dialogue_scene_requires_reaction_and_known_speaker(self):
        ep = good_episode()
        sc = ep["scenes"][3]
        sc.pop("reaction")
        sc["dialogue"][0]["speaker"] = "nguoi_la"
        rep = lint.lint_episode(ep)
        scene_codes = {i["code"] for i in rep["issues"] if i["scene"] == sc["id"]}
        self.assertIn("REACTION_MISSING", scene_codes)
        self.assertIn("UNKNOWN_SPEAKER", scene_codes)

    def test_exposition_and_long_lines_flagged(self):
        ep = good_episode()
        sc = ep["scenes"][4]
        sc["dialogue"][0]["line"] = "Như cậu biết đấy, nhà họ Thẩm có ba điều cấm khi canh linh cữu mà ai trong làng này cũng đã từng nghe kể lại từ đời ông bà."
        codes = {i["code"] for i in lint.lint_episode(ep)["issues"] if i["scene"] == sc["id"]}
        self.assertIn("EXPOSITION_LINE", codes)
        self.assertIn("LINE_TOO_LONG", codes)

    def test_motivated_camera_move_is_not_generic(self):
        self.assertTrue(lint._is_generic_motion("Slow push-in"))
        self.assertTrue(lint._is_generic_motion("slow tracking shot of the young grandson arriving"))
        self.assertFalse(lint._is_generic_motion("Slow push-in as A Sang turns and stares at the coffin"))

    def test_direct_quote_with_colon_is_not_reported_speech(self):
        self.assertIsNone(lint.REPORTED_SPEECH_RE.search('A Sáng hỏi: "Nghĩa là sao?"'))
        self.assertIsNone(lint.REPORTED_SPEECH_RE.search('Ông nói khẽ, mắt không rời quan tài: "Đừng nhìn."'.replace(", mắt không rời quan tài", " thật khẽ")))
        self.assertIsNotNone(lint.REPORTED_SPEECH_RE.search("ông nói canh linh cữu có ba điều cấm"))

    def test_each_act_needs_confrontation(self):
        ep = good_episode()
        for sc in ep["scenes"]:
            if sc["act"] == 4:
                sc["dialogue"] = sc["dialogue"][:1]
        codes = lint.lint_episode(copy.deepcopy(ep))["issue_counts"]
        self.assertIn("NO_CONFRONTATION", codes)

    def test_v3_series_episode_passes_cleanly(self):
        bible = {"characters": [
            {"id": "lam_khanh", "name": "Lâm Khánh", "cast_ref": "00_cast_sheets/cast_lam_khanh.jpg",
             "speech_style": "trầm, ngắn, thẳng vào trọng tâm", "want": "trả kỷ vật đúng chủ", "secret": "từng thoát nạn hầm xe"},
            {"id": "minh_thu", "name": "Minh Thư", "cast_ref": "00_cast_sheets/cast_minh_thu.jpg",
             "speech_style": "gấp gáp, né tránh", "want": "bán gấp căn nhà", "secret": "giấu di chúc thật"},
        ]}
        scenes = []
        for i in range(1, 16):
            scenes.append({
                "id": i, "act": 1, "scene_type": "doi_thoai",
                "beat": "Minh Thư đòi khóa cửa → Lâm Khánh chỉ vết nước trên sàn → cô sững lại",
                "characters_in_scene": ["lam_khanh", "minh_thu"],
                "blocking": "Lâm Khánh đứng cạnh tủ gỗ, Minh Thư đứng chặn cửa phòng ngủ",
                "action": "Lâm Khánh đặt chiếc chìa khóa rỉ sét lên bàn kính",
                "dialogue": [
                    {"speaker": "lam_khanh", "to": "minh_thu", "line": "Chị chắc phòng này khóa suốt ba năm?", "intent": "thử phản ứng"},
                    {"speaker": "minh_thu", "to": "lam_khanh", "line": "Tôi thuê anh dọn đồ, không phải hỏi cung.", "intent": "chặn họng"},
                ],
                "reaction": {"who": "minh_thu", "what": "mắt đảo xuống vết nước rỉ dưới khe cửa, tay siết quai túi"},
                "shot": {"size": "OTS", "angle": "eye-level", "subject": "Minh Thư", "purpose": "bắt phản ứng chột dạ", "move": "static"},
                "continuity": {"from_prev": "nối tiếng chìa khóa rơi", "carry": "vết nước dưới sàn"},
                "voiceover": "",
                "image_prompt": "Vertical 9:16 photorealistic contemporary Vietnamese apartment hallway at night, warm ceiling lamp, realistic skin",
                "motion": "Lam Khanh places the rusty key on the table as Minh Thu glances down anxiously and grips her bag; camera: locked steady OTS.",
            })
        ep = {
            "slug": "s01_can_phong_tang_bon_ep01",
            "series_id": "s01_can_phong_tang_bon",
            "channel": "phim-tam-linh-doi-thuc",
            "format": "series_doi_thuc",
            "episode_number": 1,
            "is_finale": False,
            "cliffhanger": "Cánh cửa phòng khóa trong bật mở, camera hành lang ghi lại bóng người đứng ngay sau lưng Minh Thư.",
            "character_bible": bible,
            "scenes": scenes,
        }
        rep = lint.lint_episode(ep)
        self.assertTrue(rep["passed"], rep["issues"])
        self.assertEqual(rep["mode"], "series_doi_thuc")
        self.assertGreaterEqual(rep["score"], 85)

    def test_v3_series_blocks_cliche_cast_plot_and_chinese_costume(self):
        ep = {
            "slug": "s01_bad_ep01",
            "series_id": "s01_bad",
            "channel": "phim-tam-linh-doi-thuc",
            "format": "series_doi_thuc",
            "character_bible": {"characters": [{"id": "ong_ba", "name": "Ông Ba"}]},
            "scenes": [{
                "id": 1, "act": 1, "scene_type": "dan_truyen",
                "beat": "Ông Ba giữ bí mật suốt mười lăm năm",
                "voiceover": "Ông Ba giữ bí mật này suốt mười lăm năm và chọn người kế nghiệp của mình.",
                "image_prompt": "Ancient Chinese hanfu spirit in misty palace",
                "motion": "Slow crane shot",
            }],
        }
        rep = lint.lint_episode(ep)
        self.assertFalse(rep["passed"])
        codes = rep["issue_counts"]
        for expected in ("CLICHE_RECYCLED_CAST", "CLICHE_RECYCLED_PLOT", "CHINESE_COSTUME_LEAK", "CLIFFHANGER_MISSING", "HOOK_TOO_SLOW", "CAST_REF_MISSING"):
            self.assertIn(expected, codes)

    def test_series_bible_lint_checks_story_gate(self):
        bad_bible = {"series_id": "s01", "title": "Test", "cast": [{"id": "a", "name": "Ông Ba"}], "episodes": [{"title": "Tập 1"}]}
        rep = lint.lint_series_bible(bad_bible)
        self.assertFalse(rep["passed"])
        codes = {i["code"] for i in rep["issues"]}
        self.assertIn("CLICHE_RECYCLED_CAST", codes)
        self.assertIn("CAST_TOO_SMALL", codes)


if __name__ == "__main__":
    unittest.main()
