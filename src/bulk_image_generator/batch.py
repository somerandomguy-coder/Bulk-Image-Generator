from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .filenames import sanitize_batch_name, unique_directory_path, unique_prompt_bases
from .gemini import GeminiApiError, GeminiClient
from .settings import SettingsStore

MAX_CONCURRENCY = 2
MAX_ATTEMPTS = 3


@dataclass
class BatchRequest:
    batch_name: str
    prompts: list[str]
    images_per_prompt: int
    output_root: Path


@dataclass
class ImageJob:
    prompt_index: int
    image_number: int
    prompt: str
    file_path: Path


@dataclass
class JobOutcome:
    job: ImageJob
    status: str
    attempts: int
    error: str = ""
    path: str = ""


class BatchRunner:
    def __init__(
        self,
        request: BatchRequest,
        api_key: str,
        client: GeminiClient,
        settings_store: SettingsStore,
        logger: logging.Logger,
    ) -> None:
        self.request = request
        self.api_key = api_key
        self.client = client
        self.settings_store = settings_store
        self.logger = logger
        self.cancel_event = threading.Event()
        self.lock = threading.Lock()
        self.thread: threading.Thread | None = None
        self.batch_dir: Path | None = None
        self.started_at = datetime.now()
        self.finished_at: datetime | None = None
        self.status = "Queued"
        self.message = ""
        self.total_images = len(request.prompts) * request.images_per_prompt
        self.completed_images = 0
        self.succeeded_images = 0
        self.failed_images = 0
        self.cancelled_images = 0
        self.prompt_states: list[dict[str, object]] = []

    def start(self) -> None:
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def cancel(self) -> None:
        self.cancel_event.set()
        with self.lock:
            if self.status == "Running":
                self.message = "Cancelling after running requests finish."

    def is_running(self) -> bool:
        return self.thread is not None and self.thread.is_alive()

    def snapshot(self) -> dict[str, object]:
        with self.lock:
            progress = 0
            if self.total_images:
                progress = round((self.completed_images / self.total_images) * 100, 1)
            return {
                "running": self.is_running(),
                "status": self.status,
                "message": self.message,
                "batchName": self.request.batch_name,
                "outputFolder": str(self.batch_dir) if self.batch_dir else "",
                "promptCount": len(self.request.prompts),
                "totalImages": self.total_images,
                "completedImages": self.completed_images,
                "succeededImages": self.succeeded_images,
                "failedImages": self.failed_images,
                "cancelledImages": self.cancelled_images,
                "progress": progress,
                "prompts": [dict(item) for item in self.prompt_states],
            }

    def _run(self) -> None:
        try:
            self._prepare_batch()
            self._run_jobs()
            self._finalize()
        except Exception:
            self.logger.exception("Batch failed unexpectedly")
            with self.lock:
                self.status = "Failed"
                self.message = "The batch failed unexpectedly."
                self.finished_at = datetime.now()
            self._record_recent()

    def _prepare_batch(self) -> None:
        fallback = self.started_at.strftime("Batch %Y-%m-%d %H-%M")
        batch_name = sanitize_batch_name(self.request.batch_name, fallback)
        self.request.batch_name = batch_name
        self.request.output_root.mkdir(parents=True, exist_ok=True)
        self.batch_dir = unique_directory_path(self.request.output_root, batch_name)
        self.batch_dir.mkdir(parents=True, exist_ok=False)

        bases = unique_prompt_bases(self.request.prompts)
        self.prompt_states = []
        for index, prompt in enumerate(self.request.prompts):
            self.prompt_states.append(
                {
                    "index": index + 1,
                    "prompt": prompt,
                    "base": bases[index],
                    "requested": self.request.images_per_prompt,
                    "succeeded": 0,
                    "failed": 0,
                    "cancelled": 0,
                    "status": "Queued",
                    "errors": [],
                }
            )

        with self.lock:
            self.status = "Running"
            self.message = "Generating images."
        self.logger.info("Batch started: %s", self.request.batch_name)

    def _jobs(self) -> list[ImageJob]:
        if not self.batch_dir:
            raise RuntimeError("Batch directory not prepared")
        jobs: list[ImageJob] = []
        for prompt_index, state in enumerate(self.prompt_states):
            base = str(state["base"])
            prompt = str(state["prompt"])
            for image_number in range(1, self.request.images_per_prompt + 1):
                jobs.append(
                    ImageJob(
                        prompt_index=prompt_index,
                        image_number=image_number,
                        prompt=prompt,
                        file_path=self.batch_dir / f"{base}_{image_number}.png",
                    )
                )
        return jobs

    def _run_jobs(self) -> None:
        jobs = self._jobs()
        next_job_index = 0
        futures: dict[Future[JobOutcome], ImageJob] = {}

        with ThreadPoolExecutor(max_workers=MAX_CONCURRENCY) as executor:
            while futures or next_job_index < len(jobs):
                while (
                    not self.cancel_event.is_set()
                    and next_job_index < len(jobs)
                    and len(futures) < MAX_CONCURRENCY
                ):
                    job = jobs[next_job_index]
                    next_job_index += 1
                    self._mark_prompt_running(job.prompt_index)
                    futures[executor.submit(self._execute_job, job)] = job

                if not futures:
                    break

                done, _ = wait(
                    futures.keys(), timeout=0.2, return_when=FIRST_COMPLETED
                )
                for future in done:
                    futures.pop(future)
                    outcome = future.result()
                    self._apply_outcome(outcome)

                if self.cancel_event.is_set() and not futures:
                    break

        if self.cancel_event.is_set():
            for job in jobs[next_job_index:]:
                self._apply_outcome(
                    JobOutcome(job=job, status="cancelled", attempts=0)
                )

    def _execute_job(self, job: ImageJob) -> JobOutcome:
        attempts = 0
        last_error = ""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            attempts = attempt
            if self.cancel_event.is_set():
                return JobOutcome(job=job, status="cancelled", attempts=attempts)
            try:
                image_bytes = self.client.generate_image(self.api_key, job.prompt)
                job.file_path.write_bytes(image_bytes)
                return JobOutcome(
                    job=job,
                    status="succeeded",
                    attempts=attempts,
                    path=str(job.file_path),
                )
            except GeminiApiError as exc:
                last_error = exc.friendly_message
                self.logger.info(
                    "Prompt %s image %s failed attempt %s/%s: %s",
                    job.prompt_index + 1,
                    job.image_number,
                    attempt,
                    MAX_ATTEMPTS,
                    last_error,
                )
                if not exc.retryable:
                    break
            except OSError:
                last_error = "Could not save image. Check folder permissions."
                self.logger.exception("Failed to save generated image")
                break

            if attempt < MAX_ATTEMPTS and self.cancel_event.wait(0.8 * attempt):
                return JobOutcome(job=job, status="cancelled", attempts=attempts)

        return JobOutcome(
            job=job,
            status="failed",
            attempts=attempts,
            error=last_error or "Failed after 3 attempts.",
        )

    def _mark_prompt_running(self, prompt_index: int) -> None:
        with self.lock:
            state = self.prompt_states[prompt_index]
            if state["status"] == "Queued":
                state["status"] = "Running"

    def _apply_outcome(self, outcome: JobOutcome) -> None:
        with self.lock:
            state = self.prompt_states[outcome.job.prompt_index]
            if outcome.status == "succeeded":
                state["succeeded"] = int(state["succeeded"]) + 1
                self.succeeded_images += 1
            elif outcome.status == "failed":
                state["failed"] = int(state["failed"]) + 1
                errors = list(state["errors"])
                if outcome.error and outcome.error not in errors:
                    errors.append(outcome.error)
                state["errors"] = errors
                self.failed_images += 1
            elif outcome.status == "cancelled":
                state["cancelled"] = int(state["cancelled"]) + 1
                self.cancelled_images += 1

            self.completed_images += 1
            done_for_prompt = (
                int(state["succeeded"])
                + int(state["failed"])
                + int(state["cancelled"])
            )
            if done_for_prompt >= int(state["requested"]):
                if int(state["failed"]) > 0 and int(state["succeeded"]) > 0:
                    state["status"] = "Completed with failures"
                elif int(state["failed"]) > 0:
                    state["status"] = "Failed"
                elif int(state["cancelled"]) > 0:
                    state["status"] = "Cancelled"
                else:
                    state["status"] = "Completed"

    def _finalize(self) -> None:
        with self.lock:
            if self.cancel_event.is_set():
                self.status = "Cancelled"
                self.message = "Batch cancelled. Finished images were kept."
            elif self.succeeded_images == self.total_images:
                self.status = "Completed"
                self.message = "Batch complete."
            elif self.succeeded_images == 0:
                self.status = "Failed"
                self.message = "No images were generated."
            else:
                self.status = "Completed with failures"
                self.message = "Batch completed with failures."
            self.finished_at = datetime.now()

        self._write_failed_prompts()
        self._record_recent()
        self.logger.info("Batch finished: %s", self.status)

    def _write_failed_prompts(self) -> None:
        if not self.batch_dir:
            return
        failed_states = [
            state for state in self.prompt_states if int(state.get("failed", 0)) > 0
        ]
        failed_path = self.batch_dir / "failed-prompts.txt"
        if not failed_states:
            if failed_path.exists():
                failed_path.unlink()
            return

        lines = [f"Failed prompts for {self.request.batch_name}", ""]
        for number, state in enumerate(failed_states, start=1):
            errors = state.get("errors") or ["Failed after 3 attempts."]
            if not isinstance(errors, list):
                errors = ["Failed after 3 attempts."]
            lines.extend(
                [
                    f"{number}. Prompt:",
                    str(state["prompt"]),
                    "",
                    "Error:",
                    str(errors[-1]),
                    "",
                ]
            )
        failed_path.write_text("\n".join(lines), encoding="utf-8")

    def _record_recent(self) -> None:
        if not self.batch_dir:
            return
        item = {
            "name": self.request.batch_name,
            "status": self.status,
            "path": str(self.batch_dir),
            "created_at": self.started_at.isoformat(timespec="seconds"),
            "finished_at": self.finished_at.isoformat(timespec="seconds")
            if self.finished_at
            else "",
            "prompt_count": len(self.request.prompts),
            "total_images": self.total_images,
            "images_saved": self.succeeded_images,
            "failed_images": self.failed_images,
            "cancelled_images": self.cancelled_images,
        }
        self.settings_store.add_recent_batch(item)
