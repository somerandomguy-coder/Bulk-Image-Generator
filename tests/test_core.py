from __future__ import annotations

import sys
import unittest
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
TEST_ARTIFACTS = ROOT / "test_artifacts"
TEST_ARTIFACTS.mkdir(exist_ok=True)


def fresh_dir(name: str) -> Path:
    path = TEST_ARTIFACTS / name
    if path.exists():
        shutil.rmtree(path, ignore_errors=True)
    path.mkdir(parents=True, exist_ok=True)
    return path

from bulk_image_generator.batch import BatchRequest, BatchRunner  # noqa: E402
from bulk_image_generator.cost import estimate_output_cost  # noqa: E402
from bulk_image_generator.filenames import (  # noqa: E402
    filename_base_from_prompt,
    sanitize_batch_name,
    unique_prompt_bases,
)
from bulk_image_generator.gemini import GeminiApiError  # noqa: E402
from bulk_image_generator.prompts import (  # noqa: E402
    parse_csv_columns,
    parse_csv_prompts,
    parse_prompt_lines,
)
from bulk_image_generator.settings import AppSettings, SettingsStore  # noqa: E402


class NullLogger:
    def info(self, *args, **kwargs):
        pass

    def exception(self, *args, **kwargs):
        pass


class FakeGeminiClient:
    def __init__(self, failures_before_success: int = 0, always_fail: bool = False):
        self.calls = 0
        self.failures_before_success = failures_before_success
        self.always_fail = always_fail

    def generate_image(self, api_key: str, prompt: str) -> bytes:
        self.calls += 1
        if self.always_fail or self.calls <= self.failures_before_success:
            raise GeminiApiError("Temporary failure.", retryable=True)
        return b"png-bytes"


class PromptParsingTests(unittest.TestCase):
    def test_parse_prompt_lines_ignores_empty_lines_and_keeps_duplicates(self):
        self.assertEqual(
            parse_prompt_lines("red car\n\nred car\n  blue shoe  "),
            ["red car", "red car", "blue shoe"],
        )

    def test_csv_columns_and_prompts(self):
        content = "id,description\n1,red car\n2,\n3,blue shoe\n"
        self.assertEqual(parse_csv_columns(content), ["id", "description"])
        self.assertEqual(parse_csv_prompts(content, "description"), ["red car", "blue shoe"])


class FilenameTests(unittest.TestCase):
    def test_filename_uses_first_three_meaningful_words(self):
        self.assertEqual(
            filename_base_from_prompt("A photo of a golden retriever wearing sunglasses", 1),
            "golden-retriever-wearing",
        )

    def test_filename_falls_back_to_untitled(self):
        self.assertEqual(filename_base_from_prompt("   ", 4), "untitled-4")

    def test_unique_prompt_bases_adds_duplicate_suffix(self):
        self.assertEqual(
            unique_prompt_bases(["red sports car", "red sports car"]),
            ["red-sports-car", "red-sports-car-2"],
        )

    def test_sanitize_batch_name(self):
        self.assertEqual(sanitize_batch_name('Client: Ads / "April"', "fallback"), "Client_ Ads _ _April_")
        self.assertEqual(sanitize_batch_name("   ", "fallback"), "fallback")


class SettingsAndCostTests(unittest.TestCase):
    def test_cost_estimate(self):
        self.assertEqual(estimate_output_cost(20), 0.78)

    def test_settings_defaults_and_recent_limit(self):
        temp_dir = fresh_dir("settings")
        store = SettingsStore(temp_dir / "settings.json")
        self.assertEqual(store.load().warning_threshold, 20)
        store.save(AppSettings(warning_enabled=False, warning_threshold=5))
        self.assertFalse(store.load().warning_enabled)
        self.assertEqual(store.load().warning_threshold, 5)


class BatchRunnerTests(unittest.TestCase):
    def test_batch_retries_and_saves_successful_image(self):
        temp_dir = fresh_dir("batch-success")
        settings = SettingsStore(temp_dir / "settings.json")
        runner = BatchRunner(
            request=BatchRequest(
                batch_name="Test Batch",
                prompts=["red sports car"],
                images_per_prompt=1,
                output_root=temp_dir / "out",
            ),
            api_key="fake",
            client=FakeGeminiClient(failures_before_success=1),
            settings_store=settings,
            logger=NullLogger(),
        )
        runner._run()
        snapshot = runner.snapshot()
        self.assertEqual(snapshot["status"], "Completed")
        self.assertEqual(snapshot["succeededImages"], 1)
        self.assertTrue((Path(snapshot["outputFolder"]) / "red-sports-car_1.png").exists())

    def test_batch_writes_failed_prompts_when_generation_fails(self):
        temp_dir = fresh_dir("batch-failure")
        settings = SettingsStore(temp_dir / "settings.json")
        runner = BatchRunner(
            request=BatchRequest(
                batch_name="Test Batch",
                prompts=["red sports car"],
                images_per_prompt=1,
                output_root=temp_dir / "out",
            ),
            api_key="fake",
            client=FakeGeminiClient(always_fail=True),
            settings_store=settings,
            logger=NullLogger(),
        )
        runner._run()
        snapshot = runner.snapshot()
        failed_path = Path(snapshot["outputFolder"]) / "failed-prompts.txt"
        self.assertEqual(snapshot["status"], "Failed")
        self.assertTrue(failed_path.exists())
        self.assertIn("red sports car", failed_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
