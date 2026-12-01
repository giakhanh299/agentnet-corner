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
    samples = [
        ("A Sáng thấy mèo đen → đạo sĩ đặt đèn dầu", "Mèo đen. Đèn dầu. Nắp áo quan.", "Nghĩa là sao, thầy?"),
        ("Gió lùa tắt nến góc trái → đạo sĩ giữ tay cậu", "Đừng thắp vội. Nghe tiếng gõ đi.", "Có người ở bên trong sao?"),
        ("Tiếng gõ ba nhịp vang dưới nắp gỗ → hai người nhìn nhau", "Không phải gió đập cửa sổ.", "Vậy ai nằm dưới lớp ván?"),
        ("A Sáng soi đèn khe hở → thấy vạt áo gấm đỏ cũ", "Áo này chú hai mua tuần trước.", "Sao lại nằm trong quan tài ông nội?"),
        ("Đạo sĩ rút chiếc chìa khóa đồng → chỉ vết cào mới", "Chốt đồng bị bẻ từ bên trong.", "Ông nội tự mở nắp được sao?"),
        ("Cánh cửa từ đường bật hé → bà Tư bưng bát tro đứng chờ", "Sao thím lại cầm bát tro giờ này?", "Đi qua hành lang tránh gió thôi."),
        ("Đạo sĩ hất vạt áo bà Tư → lộ đôi dép ướt bùn giếng", "Ngoài sân tạnh rồi, bùn đâu ở giếng?", "Đừng hỏi nhiều, giữ im chuyện này!"),
        ("A Sáng nhớ lại đêm trước → đối chất trực diện bà Tư", "Chính thím khóa cổng lúc canh ba.", "Tao chỉ làm theo lời anh cả mày!"),
        ("Ông Cả bước ra từ sau cột → tay cầm giấy sang tên đất", "Ký xong rồi thì đừng mở nắp nữa.", "Chú hại ông nội vì mảnh vườn sao?"),
        ("Nắp quan tài bật mở → ông nội ngồi dậy trước mặt cả nhà", "Tao giả ngất ba ngày mới thấy rõ lòng tụi bây.", "Cha... con trót dại nghe lời người ngoài!"),
        ("Đạo sĩ thu giấy tờ trao tận tay A Sáng → trời vừa hửng", "Giữ lấy gia phả sạch sẽ đừng bán rẻ.", "Con xin giữ trọn nếp nhà mình."),
    ]
    scenes = []
    for i in range(1, 13):
        sc = acted_scene(i, (i - 1) // 3 + 1)
        if i >= 2:
            bt, l1, l2 = samples[i - 2]
            sc["beat"] = bt
            sc["action"] = f"Hành động cảnh {i}: {bt.split('→')[0].strip()}"
            sc["dialogue"][0]["line"] = l1
            sc["dialogue"][1]["line"] = l2
            sc["voiceover"] = f"{bt}. \"{l1}\" \"{l2}\""
        scenes.append(sc)
    scenes[0]["scene_type"] = "dan_truyen"
    for k in ("dialogue", "reaction", "blocking", "action"):
        scenes[0].pop(k, None)
    scenes[0]["voiceover"] = "Đêm mưa cuối làng, nhà họ Thẩm thắp nến trắng suốt ba đêm."
    scenes[0]["motion"] = "Rain streams off the eaves as the figure turns toward the doorway where candle flames shiver; camera: crane down slowly to reveal the coffin."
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
        beats = [
            ("Minh Thư đẩy cửa hối dọn → Lâm Khánh chỉ ổ khóa trầy → cô khựng lại", "Chị chắc phòng này khóa suốt ba năm?", "Tôi thuê anh dọn đồ, đừng hỏi nhiều."),
            ("Khánh cúi xuống soi bụi cửa → thấy dấu kéo lê vali → Thư giật chìa khóa", "Vali nào kéo ra khỏi phòng lúc rạng sáng?", "Đồ bỏ đi của người giúp việc cũ thôi."),
            ("Thư mở tủ gỗ gõ → mùi nước mưa lạnh xộc ra → cô vội đóng sập lại", "Sao trong tủ khô lại có mùi bùn sình?", "Mùa mưa tường ẩm, anh đừng chạm tủ thờ."),
            ("Khánh soi đèn pin vào khe tủ → thấy vệt bùn giày nữ → Thư sầm mặt", "Đôi cao gót đế đỏ kia là của ai?", "Tôi bảo anh ra ngoài phòng khách ngay."),
            ("Đèn hành lang chớp tắt → Khánh nhìn sang gương → thấy bóng áo tím thoáng qua", "Chị thấy gì sau lưng mình không?", "Đừng có bày trò dọa người để vòi thêm tiền."),
            ("Thư nhấc hộp sắt cũ định giấu → hộp bật nắp rơi ống hít hen suyễn", "Bà cụ bị hen sao không có ống hít bên người?", "Má tôi để quên ở bệnh viện từ tuần trước."),
            ("Khánh nhặt phiếu thuốc ghi ngày hôm qua → chìa ra trước mặt Thư", "Hiệu thuốc mới bán hộp này tối hôm kia.", "Anh lấy quyền gì lục đồ riêng nhà tôi?"),
            ("Thư định giật phiếu thuốc → chiếc điện thoại bàn bất ngờ đổ chuông 02:17", "Ai gọi máy bàn giờ này khi dây đã rút?", "Chắc chập mạch, cúp cầu dao đi!"),
            ("Khánh áp tai vào ống nghe → vang tiếng đập cửa gỗ từ phòng tầng ba", "Tiếng đập cửa phát ra ngay trên đầu mình.", "Không có ai trên đó hết, anh nghe nhầm rồi!"),
            ("Hai người lao lên cầu thang → thấy vũng nước mưa đọng ngay bậc thứ năm", "Trời ngoài hiên tạnh rồi, nước đâu trên lầu?", "Mái tôn dột, đừng bước lại gần phòng đó."),
            ("Khánh chỉ vết năm đầu ngón tay hằn trên kính cửa phòng khóa ngoài", "Vết tay này ấn từ bên trong ra.", "Câm miệng! Cầm tiền rồi cút khỏi nhà tôi!"),
            ("Thư rút cọc tiền ném vào ngực Khánh → Khánh giữ tay cô lại nhìn thẳng", "Chị sợ tôi mở cửa hay sợ người bên trong?", "Ông ấy không còn nữa thì mở làm gì!"),
            ("Ổ khóa đồng trên cửa phòng tầng ba tự xoay tách một tiếng vang dội", "Ổ khóa tự mở rồi, không phải tôi đụng.", "Khoan đã... chìa khóa tôi vẫn giữ trong túi!"),
            ("Cánh cửa gỗ hé rộng → bóng người in dài trên sàn hành lang tối", "Má... không thể nào là má được...", "Lùi lại ngay, đừng gọi tên bà ấy lúc này."),
            ("Khánh giơ đèn pin rọi vào phòng → khung hình camera hành lang chớp đỏ", "Camera phòng này chưa hề tắt đêm qua.", "Tắt nó đi! Tôi không muốn thấy gì hết!"),
        ]
        scenes = []
        for i, (bt, l1, l2) in enumerate(beats, 1):
            scenes.append({
                "id": i, "act": (i - 1) // 5 + 1, "scene_type": "doi_thoai",
                "beat": bt,
                "characters_in_scene": ["lam_khanh", "minh_thu"],
                "blocking": f"Vị trí cảnh {i}: Lâm Khánh đứng cạnh bàn/cửa, Minh Thư đối diện giữ khoảng cách",
                "action": f"Hành động cảnh {i}: Lâm Khánh đưa vật chứng mới về phía Minh Thư",
                "dialogue": [
                    {"speaker": "lam_khanh", "to": "minh_thu", "line": l1, "intent": "truy vấn manh mối"},
                    {"speaker": "minh_thu", "to": "lam_khanh", "line": l2, "intent": "chối bỏ phòng thủ"},
                ],
                "reaction": {"who": "minh_thu", "what": "ánh mắt đảo nhanh, siết chặt quai túi"},
                "shot": {"size": "OTS", "angle": "eye-level", "subject": "Minh Thư", "purpose": "bắt phản ứng chột dạ", "move": "static"},
                "continuity": {"from_prev": f"nối thẳng diễn biến cảnh {i - 1}", "carry": "vết nước dưới sàn"},
                "voiceover": "",
                "image_prompt": "Vertical 9:16 photorealistic contemporary Vietnamese apartment hallway at night, warm ceiling lamp, realistic skin",
                "motion": "Lam Khanh steps forward holding evidence as Minh Thu flinches and grips her bag; camera: locked steady OTS.",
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

    def test_duplicate_scene_beats_and_broken_order_are_blocked(self):
        ep = good_episode()
        ep["scenes"][4]["voiceover"] = ep["scenes"][3]["voiceover"]
        ep["scenes"][4]["beat"] = ep["scenes"][3]["beat"]
        ep["scenes"][4]["action"] = ep["scenes"][3]["action"]
        ep["scenes"][4]["dialogue"] = copy.deepcopy(ep["scenes"][3]["dialogue"])
        ep["scenes"][2]["id"] = 99
        rep = lint.lint_episode(ep)
        self.assertFalse(rep["passed"])
        codes = rep["issue_counts"]
        self.assertIn("DUPLICATE_SCENE_BEAT", codes)
        self.assertIn("SCENE_ORDER_CORRUPT", codes)

    def test_shot_reverse_shot_single_speaker_per_clip_passes(self):
        ep = good_episode()
        ep["channel"] = "phim-tam-linh-doi-thuc"
        ep["format"] = "series_doi_thuc"
        ep["production_profile"] = "thoai_truc_tiep_da_vai"
        ep["cliffhanger"] = "Cánh cửa bật mở."
        ep["character_bible"] = {"characters": [
            {"id": "minh_thu", "name": "Minh Thư", "cast_ref": "00_cast_sheets/cast_minh_thu.jpg", "speech_style": "ngắn", "want": "che giấu", "secret": "chìa khóa"},
            {"id": "lam_khanh", "name": "Lâm Khánh", "cast_ref": "00_cast_sheets/cast_lam_khanh.jpg", "speech_style": "thẳng", "want": "tìm sự thật", "secret": "bằng chứng"},
        ]}
        ep["scenes"][0]["scene_type"] = "hanh_dong"
        ep["scenes"][0]["beat"] = "Lâm Khánh đẩy cửa bước vào hành lang tối."
        ep["scenes"][0]["blocking"] = "Lâm Khánh đứng trước cửa gỗ"
        ep["scenes"][0]["action"] = "Lâm Khánh đẩy cánh cửa bật mở trong đêm mưa"
        ep["scenes"][0]["voiceover"] = ""
        distinct_lines = [
            ("Minh Thư giật chìa khóa đồng → giấu sau lưng", "Cô khóa phòng từ mấy giờ?", "Cửa hỏng nên đóng tạm."),
            ("Lâm Khánh soi đèn pin khe sàn → thấy vết bùn", "Dép ai dính sình đen?", "Khách xem nhà hôm qua."),
            ("Tiếng bước chân vang trên gác → đèn vụt tắt", "Ai đi lại trên tầng ba?", "Gió lùa sập cánh chớp."),
            ("Khánh nhặt phiếu thuốc rơi góc tủ → đọc ngày", "Hộp thuốc mới mua đêm qua.", "Bà cụ để quên tuần trước."),
            ("Thư giật xấp giấy trên bàn → xé nửa trang", "Chị giấu di chúc của ai?", "Đừng xía chuyện nhà người."),
            ("Ổ khóa đồng tự xoay tách → cửa bật hé", "Tôi chưa hề chạm tay vào.", "Lùi lại ngay lập tức!"),
            ("Mùi nước lạnh tràn hành lang → kính mờ sương", "Sao hơi nước bám dày thế?", "Mưa tạt qua khe ngói vỡ."),
            ("Khánh đẩy cửa bước vào → thấy hộp thiếc rỗng", "Kỷ vật bên trong đâu mất?", "Người thân mang về quê rồi."),
            ("Thư quỳ sụp xuống thềm → giọng run hẳn", "Cảnh sát sắp tới đầu ngõ.", "Tôi chỉ sợ mất căn nhà."),
            ("Chuông cửa reo gấp gáp → ánh đèn xanh chớp", "Mở cổng đón đoàn kiểm tra.", "Cho tôi thêm năm phút!"),
            ("Khánh đặt chiếc hộp lên bàn → trời hửng sáng", "Mọi chuyện kết thúc tại đây.", "Tôi xin nhận lỗi với chú."),
        ]
        for i, sc in enumerate(ep["scenes"][1:], 1):
            sp = "minh_thu" if i % 2 == 1 else "lam_khanh"
            to = "lam_khanh" if sp == "minh_thu" else "minh_thu"
            bt, l1, l2 = distinct_lines[i - 1]
            sc["beat"] = bt
            sc["action"] = bt.split("→")[0].strip()
            sc["dialogue"] = [{"speaker": sp, "to": to, "line": l1 if sp == "lam_khanh" else l2, "intent": "đối chất"}]
            sc["reaction"] = {"who": to, "what": "siết chặt quai đèn nín thở"}
            sc["voiceover"] = ""
        rep = lint.lint_episode(ep)
        self.assertTrue(rep["passed"], rep["issues"])
        self.assertNotIn("MULTI_SPEAKER_CLIP", rep["issue_counts"])


if __name__ == "__main__":
    unittest.main()
