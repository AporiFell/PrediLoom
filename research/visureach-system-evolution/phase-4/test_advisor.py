from dataclasses import replace
import unittest

from advisor import Need, View, PROFILES, advise, discover

TOOLS = {k: dict(description=k, inputSchema={"properties": dict.fromkeys(fields)})
         for k, (_, fields) in PROFILES.items()}
CLOCK = (0, 125, 260, 375, 500, 610, 750, 900, 1000)
OPEN = View(CLOCK, "1/1000", CLOCK, "unknown", "unseen_frames")
ASK = Need("exists", caption_hint=True)


class Planner(unittest.TestCase):
    def test_discovery_and_conditions(self):
        names = discover(TOOLS, ("original",), uncertain=["source_resample"])
        self.assertEqual(names, dict(matches=["delivery_request"], possible_with_unknown=["source_resample"]))
        self.assertEqual(discover(TOOLS, ("measurement", "region"))["matches"], ["relation_figure2"])
        bad = dict(TOOLS, claim_verify=dict(description="changed", inputSchema={"properties": {}}))
        self.assertEqual(advise(Need("point", 0), OPEN, bad).decision, "stop_unknown")
        self.assertEqual(advise(Need("point", 0), OPEN, TOOLS).choice.args["pts"], [0])

    def test_alternatives_and_feedback(self):
        start = advise(ASK, OPEN, TOOLS)
        self.assertEqual(start.choice.tool, "video_text_search")
        self.assertEqual(start.alternatives[0].tool, "delivery_request")
        local = replace(OPEN, subtitle="cue", cue=(125, 260, 375, 500))
        self.assertEqual(advise(ASK, local, TOOLS).choice.args["pts"], list(local.cue))
        wider = replace(local, unseen=(0, 610, 750, 900, 1000))
        self.assertEqual(advise(ASK, wider, TOOLS).choice.tool, "change_search")
        hit = replace(wider, changes=(-1, 125, 750, 910, 1200))
        self.assertEqual(advise(ASK, hit, TOOLS).choice.args["pts"], [750])
        fallback = replace(wider, changes=())
        self.assertEqual(advise(ASK, fallback, TOOLS).choice.args["pts"], [0, 610, 900, 1000])

    def test_roi_only_with_known_mapping(self):
        local = replace(OPEN, analysis_roi=(8, 8, 24, 24))
        result = advise(Need("exists"), local, TOOLS)
        self.assertEqual(result.choice.tool, "evidence_search")
        self.assertEqual(result.choice.args["xywh_analysis"], [8, 8, 24, 24])
        self.assertEqual(advise(Need("exists"), OPEN, TOOLS).choice.tool, "change_search")

    def test_no_hit_does_not_prune(self):
        for subtitle in ("no_match", "failed", "unavailable", "partial_page"):
            more = replace(OPEN, subtitle=subtitle, failed=("change_search", "evidence_search"))
            result = advise(ASK, more, TOOLS)
            self.assertEqual(result.decision, "recheck")
            self.assertEqual(result.choice.args["pts"], [0, 375, 610, 1000])

    def test_prefix_interruption_and_dispute(self):
        prefix = replace(OPEN, witness=375, unseen=(0, 260, 500, 1000))
        result = advise(Need("first"), prefix, TOOLS)
        self.assertEqual(result.choice.args["pts"], [0, 260])
        self.assertEqual(advise(ASK, prefix, TOOLS, paused=True).decision, "pause")
        done = replace(prefix, status="present", reason="witness")
        self.assertEqual(advise(ASK, done, TOOLS).decision, "stop_supported")
        self.assertEqual(advise(ASK, done, TOOLS, reread=375).choice.args["pts"], [375])
        self.assertEqual(advise(ASK, replace(OPEN, unseen=(), reason="unreadable"), TOOLS).decision,
                         "stop_unknown")

    def test_no_terminal_inference_from_attempt_status(self):
        for state in ("budget_exhausted", "failed", "no_match", "completed"):
            result = advise(ASK, replace(OPEN, status=state), TOOLS)
            self.assertEqual(result.decision, "stop_unknown")
        with self.assertRaises(ValueError):
            advise(ASK, replace(OPEN, status="absent_on_frame_set"), TOOLS)
        with self.assertRaises(ValueError):
            advise(Need("first"), replace(OPEN, status="first", witness=125, unseen=(0,)), TOOLS)
        with self.assertRaises(ValueError):
            advise(Need("compare", 125), replace(OPEN, status="agreement", witness=125, unseen=()), TOOLS)

    def test_separate_subjects(self):
        for kind in ("identity", "click", "persistence"):
            self.assertIsNone(advise(Need(kind), OPEN, TOOLS).choice)
        speech = Need("speech")
        self.assertEqual(advise(speech, OPEN, TOOLS).choice.args["channel"], "asr")
        self.assertIsNone(advise(speech, replace(OPEN, asr="dependency_missing"), TOOLS).choice)
        with self.assertRaises(ValueError):
            advise(Need("compare", 501), OPEN, TOOLS)
        with self.assertRaises(ValueError):
            Need("point")
        with self.assertRaises(ValueError):
            Need("maybe_first")
