import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from cms_datadrift.detectors import analyze_batch, calibrate_detectors
from cms_datadrift.evaluation import compute_metrics
from cms_datadrift.pipeline import run_experiment
from cms_datadrift.scenarios import generate_altered_cases
from cms_datadrift.split import make_batches, split_by_event


def sample_frame(size=2400):
    return pd.DataFrame({
        "Run": [1] * size,
        "Event": list(range(size)),
        "M": [float(i % 80 + 1) for i in range(size)],
        "pt1": [float(i % 31 + 1) for i in range(size)],
        "pt2": [float(i % 23 + 1) for i in range(size)],
        "source_row": list(range(2, size + 2)),
    })


class SplitTests(unittest.TestCase):
    def test_missing_event_key_fails_clearly(self):
        frame = sample_frame(10)
        frame.loc[0, "Event"] = None
        with self.assertRaisesRegex(ValueError, "missing Run or Event"):
            split_by_event(frame, seed=2027)

    def test_split_is_repeatable_disjoint_and_keeps_event_groups_together(self):
        frame = sample_frame(100)
        frame = pd.concat([frame, frame.iloc[[0]].assign(source_row=102)], ignore_index=True)
        sizes = {"reference": 0.4, "calibration": 0.3, "evaluation": 0.3}
        first = split_by_event(frame, sizes, seed=2027)
        second = split_by_event(frame, sizes, seed=2027)
        self.assertEqual({k: v.source_row.tolist() for k, v in first.items()},
                         {k: v.source_row.tolist() for k, v in second.items()})
        self.assertEqual(sum(len(value) for value in first.values()), len(frame))
        event_sets = [set(zip(value.Run, value.Event)) for value in first.values()]
        self.assertTrue(all(event_sets[a].isdisjoint(event_sets[b]) for a in range(3) for b in range(a + 1, 3)))
        self.assertEqual(len(make_batches(first["evaluation"], 10, "eval")), 3)


class ScenarioTests(unittest.TestCase):
    def test_each_generated_copy_matches_the_declared_intervention(self):
        frame = sample_frame(2400)
        batches = [(f"eval-{i:02d}", frame.iloc[i * 200:(i + 1) * 200].copy().reset_index(drop=True)) for i in range(12)]
        sources = dict(batches)
        thresholds = calibrate_detectors(frame, [batch for _, batch in batches], seed=2027,
                                         variables=("M", "pt1"), sample_size=150)
        with tempfile.TemporaryDirectory() as tmp:
            cases = generate_altered_cases(batches, Path(tmp), seed=2027)
            self.assertEqual(len(cases), 12)
            self.assertEqual(len({case["source_batch_id"] for case in cases}), 12)
            expected_scenarios = {(kind, level, repetition) for kind, levels in
                                  (("missing", (0.05, 0.15)), ("duplicate", (0.10, 0.25)),
                                   ("mass_shift", (0.20, 0.60)))
                                  for level in levels for repetition in (1, 2)}
            self.assertEqual({(case["type"], case["intensity"], case["repetition"]) for case in cases}, expected_scenarios)
            for case in cases:
                with self.subTest(case=case["case_id"]):
                    source = sources[case["source_batch_id"]]
                    altered = pd.read_csv(Path(tmp) / case["file"])
                    chosen = set(case["modified_source_rows"])
                    self.assertEqual(len(chosen), round(len(source) * case["intensity"]))
                    self.assertEqual(case["modified_count"], len(chosen))
                    selected = source["source_row"].isin(chosen)
                    self.assertEqual(int(selected.sum()), len(chosen))
                    original_part = altered.iloc[:len(source)].reset_index(drop=True)
                    if case["type"] == "missing":
                        self.assertTrue(original_part.loc[selected, "M"].isna().all())
                        pd.testing.assert_frame_equal(original_part.loc[~selected].reset_index(drop=True), source.loc[~selected].reset_index(drop=True), check_dtype=False)
                        pd.testing.assert_frame_equal(original_part.drop(columns="M"), source.drop(columns="M"), check_dtype=False)
                        analysis = analyze_batch(altered, frame, thresholds, case["case_id"], sample_size=150)
                        self.assertEqual(analysis["quality"]["missing_count"], len(chosen))
                        self.assertIn("missing_values_above_clean_threshold", analysis["rule_reasons"])
                    elif case["type"] == "duplicate":
                        pd.testing.assert_frame_equal(original_part, source, check_dtype=False)
                        appended = altered.iloc[len(source):].sort_values("source_row").reset_index(drop=True)
                        expected = source.loc[selected].sort_values("source_row").reset_index(drop=True)
                        pd.testing.assert_frame_equal(appended, expected, check_dtype=False)
                        self.assertEqual(int(altered.duplicated(["Run", "Event"]).sum()), len(chosen))
                        analysis = analyze_batch(altered, frame, thresholds, case["case_id"], sample_size=150)
                        self.assertEqual(analysis["quality"]["duplicate_rows"], len(chosen))
                        self.assertIn("duplicate_rows_above_clean_threshold", analysis["rule_reasons"])
                    else:
                        self.assertEqual(len(altered), len(source))
                        pd.testing.assert_frame_equal(original_part.drop(columns="M"), source.drop(columns="M"), check_dtype=False)
                        pd.testing.assert_series_equal(original_part.loc[~selected, "M"], source.loc[~selected, "M"], check_dtype=False)
                        pd.testing.assert_series_equal(original_part.loc[selected, "M"], source.loc[selected, "M"] * 1.2, check_dtype=False, rtol=1e-12, atol=1e-12)

    def test_creates_twelve_seeded_labelled_copies_without_mutating_sources(self):
        frame = sample_frame(2400)
        batches = [(f"eval-{i:02d}", frame.iloc[i * 200:(i + 1) * 200].copy()) for i in range(12)]
        original = frame.copy(deep=True)
        with tempfile.TemporaryDirectory() as tmp:
            manifest = generate_altered_cases(batches, Path(tmp), seed=2027)
            self.assertEqual(len(manifest), 12)
            self.assertTrue((Path(tmp) / "manifest.json").is_file())
            self.assertEqual({x["type"] for x in manifest}, {"missing", "duplicate", "mass_shift"})
            for case in manifest:
                changed = pd.read_csv(Path(tmp) / case["file"])
                if case["type"] == "missing":
                    self.assertEqual(int(changed.M.isna().sum()), case["modified_count"])
                elif case["type"] == "duplicate":
                    self.assertEqual(len(changed) - case["original_rows"], case["modified_count"])
                else:
                    self.assertEqual(case["modified_count"], round(case["original_rows"] * case["intensity"]))
            with tempfile.TemporaryDirectory() as second_tmp:
                second = generate_altered_cases(batches, Path(second_tmp), seed=2027)
                self.assertEqual([case["sha256"] for case in manifest], [case["sha256"] for case in second])
        pd.testing.assert_frame_equal(frame, original)


class DetectorTests(unittest.TestCase):
    def test_rules_and_ks_explain_a_mass_shift(self):
        reference = sample_frame(2000)
        clean = [sample_frame(2000).iloc[i:i + 2000] for i in range(1)]
        thresholds = calibrate_detectors(reference, clean, seed=2027, variables=("M", "pt1"), sample_size=500)
        changed = sample_frame(2000)
        changed.loc[:1199, "M"] *= 1.2
        result = analyze_batch(changed, reference, thresholds, "altered", seed=2027, variables=("M", "pt1"), sample_size=500)
        self.assertFalse(result["decisions"]["rules"])
        self.assertTrue(result["decisions"]["statistical"])
        self.assertTrue(result["decisions"]["combined"])
        self.assertIn("M", result["statistics"])
        self.assertGreater(result["statistics"]["M"]["D"], result["statistics"]["M"]["threshold"])

    def test_missing_measurement_alerts_under_rules_and_combination(self):
        reference = sample_frame(1000)
        clean = [sample_frame(1000)]
        thresholds = calibrate_detectors(reference, clean, seed=2027, variables=("M", "pt1"), sample_size=500)
        changed = sample_frame(1000)
        changed.loc[:99, "M"] = float("nan")
        result = analyze_batch(changed, reference, thresholds, "missing", seed=2027, variables=("M", "pt1"), sample_size=500)
        self.assertTrue(result["decisions"]["rules"])
        self.assertTrue(result["decisions"]["combined"])

    def test_metrics_count_missed_and_false_alarms(self):
        records = []
        for case_id, altered, decisions in [
            ("a", True, {"rules": True, "statistical": False, "combined": True}),
            ("b", True, {"rules": False, "statistical": False, "combined": False}),
            ("c", False, {"rules": True, "statistical": False, "combined": True}),
            ("d", False, {"rules": False, "statistical": False, "combined": False}),
        ]:
            records.append({"case_id": case_id, "type": "missing" if altered else "clean", "intensity": 0,
                            "is_altered": altered, "decisions": decisions})
        metrics = compute_metrics(records)
        self.assertEqual(metrics["overall"]["rules"]["TP"], 1)
        self.assertEqual(metrics["overall"]["rules"]["FP"], 1)
        self.assertEqual(metrics["overall"]["rules"]["FN"], 1)
        self.assertEqual(metrics["overall"]["combined"]["false_alarm_rate"], 0.5)


class PipelineTests(unittest.TestCase):
    def test_reference_statistics_include_missing_values_and_duplicate_events(self):
        from cms_datadrift.pipeline import reference_statistics
        reference = sample_frame(4)
        reference.loc[1, "Event"] = reference.loc[0, "Event"]
        reference.loc[2, "M"] = float("nan")
        stats = reference_statistics(reference, "example-hash")
        self.assertEqual(stats["duplicate_run_event_rows"], 1)
        self.assertEqual(stats["duplicate_rate"], 0.25)
        self.assertEqual(stats["columns"]["M"]["missing_count"], 1)
        self.assertEqual(stats["columns"]["M"]["missing_rate"], 0.25)
        self.assertEqual(stats["columns"]["M"]["finite_count"], 3)
        self.assertAlmostEqual(stats["columns"]["M"]["mean"], 7 / 3)

    def test_reference_statistics_are_saved_with_the_original_data_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.csv"
            sample_frame(2000).drop(columns="source_row").to_csv(source, index=False)
            config = {"seed": 2027, "split_fractions": {"reference": 0.4, "calibration": 0.3, "evaluation": 0.3},
                      "batch_size": 20, "sample_size": 15, "variables": ["M", "pt1"]}
            summary = run_experiment(source, root / "results", root / "data", config)
            stats = json.loads((root / "results" / "reference_statistics.json").read_text(encoding="utf-8"))
            reference = pd.read_csv(root / "data" / "reference" / "reference.csv")
            self.assertEqual(stats["source_sha256"], summary["source_sha256"])
            self.assertEqual(stats["row_count"], len(reference))
            self.assertEqual(stats["duplicate_run_event_rows"], 0)
            self.assertEqual(stats["duplicate_rate"], 0.0)
            for column in ("M", "pt1"):
                self.assertEqual(stats["columns"][column]["missing_count"], 0)
                self.assertEqual(stats["columns"][column]["missing_rate"], 0.0)
                self.assertAlmostEqual(stats["columns"][column]["mean"], reference[column].mean())
                self.assertAlmostEqual(stats["columns"][column]["median"], reference[column].median())
            self.assertEqual(summary["results"]["reference_statistics"], "reference_statistics.json")

    def test_run_writes_reproducible_machine_readable_results_and_figures(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.csv"
            sample_frame(2000).drop(columns="source_row").to_csv(source, index=False)
            config = {"seed": 2027, "split_fractions": {"reference": 0.4, "calibration": 0.3, "evaluation": 0.3},
                      "batch_size": 20, "sample_size": 15, "variables": ["M", "pt1"]}
            output = root / "results"
            run_experiment(source, output, root / "data", config)
            summary = json.loads((output / "run_summary.json").read_text(encoding="utf-8"))
            cases = pd.read_csv(output / "case_results.csv")
            self.assertEqual(summary["altered_cases"], 12)
            self.assertGreaterEqual(summary["clean_cases"], 5)
            self.assertEqual(len(cases), 42)
            self.assertTrue((output / "metrics.json").is_file())
            self.assertTrue((output / "figures" / "distributions.png").is_file())
            self.assertTrue((output / "figures" / "detection_metrics.png").is_file())
            full_cases = json.loads((output / "cases.json").read_text(encoding="utf-8"))
            mass_cases = [case for case in full_cases if case["type"] == "mass_shift"]
            self.assertEqual({case["intensity"] for case in mass_cases}, {0.2, 0.6})
            for case in mass_cases:
                with self.subTest(case=case["case_id"]):
                    for variable in ("M", "pt1"):
                        result = case["statistics"][variable]
                        self.assertIsNotNone(result["D"])
                        self.assertIsNotNone(result["threshold"])
                        self.assertEqual(result["alert"], result["D"] > result["threshold"])
                    self.assertEqual(case["decisions"]["combined"],
                                     case["decisions"]["rules"] or case["decisions"]["statistical"])
            first_cases = (output / "case_results.csv").read_bytes()
            run_experiment(source, root / "results-repeat", root / "data-repeat", config)
            self.assertEqual(first_cases, (root / "results-repeat" / "case_results.csv").read_bytes())
            self.assertEqual(summary["source_sha256"], json.loads((root / "results-repeat" / "run_summary.json").read_text(encoding="utf-8"))["source_sha256"])


if __name__ == "__main__":
    unittest.main()
