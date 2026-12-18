"""Batch conversion orchestration with per-item progress, cancellation, conflict handling, and summary."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Literal

from universal_image_studio.codecs.base import EncodeOptions
from universal_image_studio.services.conversion_service import (
    ConversionRequest,
    ConversionService,
)
from universal_image_studio.workers import CancellationToken

ConflictPolicy = Literal["rename", "skip", "overwrite"]


@dataclass(slots=True)
class BatchItemResult:
    index: int
    source_path: Path
    output_path: Path | None
    status: Literal["succeeded", "failed", "skipped", "cancelled"]
    message: str
    source_size_bytes: int = 0
    output_size_bytes: int = 0


@dataclass(slots=True)
class BatchSummary:
    total: int
    succeeded: int
    failed: int
    skipped: int
    cancelled: int
    total_source_bytes: int
    total_output_bytes: int
    elapsed_ms: float
    items: list[BatchItemResult] = field(default_factory=list)

    @property
    def summary_text(self) -> str:
        return (
            f"Completed {self.total} items in {self.elapsed_ms / 1000.0:.2f}s — "
            f"{self.succeeded} succeeded, {self.failed} failed, "
            f"{self.skipped} skipped, {self.cancelled} cancelled."
        )


class BatchService:
    """Executes multi-file conversions resiliently with cancellation and conflict resolution."""

    def __init__(self, conversion_service: ConversionService) -> None:
        self.conversion_service = conversion_service

    def _resolve_conflict_filename(
        self,
        source_path: Path,
        target_format_id: str,
        output_dir: Path,
        policy: ConflictPolicy,
    ) -> tuple[str | None, bool, str | None]:
        """Return (custom_stem, allow_overwrite, skip_reason)."""
        spec = self.conversion_service.registry.get_spec(target_format_id)
        if spec is None:
            return None, False, f"Unsupported target format: {target_format_id}"
        ext = spec.extensions[0]
        candidate = output_dir / f"{source_path.stem}{ext}"
        is_same_file = candidate.resolve() == source_path.resolve() if candidate.exists() else False

        if not candidate.exists():
            return source_path.stem, False, None

        if policy == "skip":
            return None, False, f"Skipped (target exists: {candidate.name})"
        if policy == "overwrite":
            if is_same_file:
                # Never overwrite source silently in batch mode; auto-rename instead for safety
                pass
            else:
                return source_path.stem, True, None

        # Auto-rename to unique stem
        counter = 1
        while True:
            new_stem = f"{source_path.stem}_{counter}"
            if not (output_dir / f"{new_stem}{ext}").exists():
                return new_stem, False, None
            counter += 1

    def run_batch(
        self,
        source_paths: list[Path],
        target_format_id: str,
        output_dir: Path,
        *,
        options: EncodeOptions | None = None,
        conflict_policy: ConflictPolicy = "rename",
        token: CancellationToken | None = None,
        item_cb: Callable[[int, str, str, int], None] | None = None,
        progress_cb: Callable[[int, str], None] | None = None,
    ) -> BatchSummary:
        t0 = time.perf_counter()
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        opts = options or EncodeOptions()

        results: list[BatchItemResult] = []
        total = len(source_paths)
        succeeded = failed = skipped = cancelled = 0
        total_src = total_out = 0

        for idx, src in enumerate(source_paths):
            if token is not None and token.is_cancelled:
                for rem_idx in range(idx, total):
                    rem_src = source_paths[rem_idx]
                    msg = "Cancelled"
                    if item_cb:
                        item_cb(rem_idx, "Cancelled", msg, 0)
                    results.append(
                        BatchItemResult(
                            index=rem_idx,
                            source_path=rem_src,
                            output_path=None,
                            status="cancelled",
                            message=msg,
                        )
                    )
                    cancelled += 1
                break

            if item_cb:
                item_cb(idx, "Processing", f"Decoding {src.name}...", 0)

            try:
                src_size = src.stat().st_size if src.exists() else 0
                stem, allow_ow, skip_msg = self._resolve_conflict_filename(
                    src, target_format_id, output_dir, conflict_policy
                )
                if skip_msg is not None:
                    skipped += 1
                    if item_cb:
                        item_cb(idx, "Skipped", skip_msg, 0)
                    results.append(
                        BatchItemResult(
                            index=idx,
                            source_path=src,
                            output_path=None,
                            status="skipped",
                            message=skip_msg,
                            source_size_bytes=src_size,
                        )
                    )
                else:
                    req = ConversionRequest(
                        source_path=src,
                        target_format_id=target_format_id,
                        output_dir=output_dir,
                        output_filename=stem,
                        options=opts,
                        allow_overwrite=allow_ow,
                        allow_animation_flatten=False,
                    )
                    conv_res = self.conversion_service.convert_file(src, req)
                    succeeded += 1
                    total_src += conv_res.source_size_bytes
                    total_out += conv_res.output_size_bytes
                    msg = f"Saved {conv_res.output_path.name}"
                    if item_cb:
                        item_cb(idx, "Done", msg, conv_res.output_size_bytes)
                    results.append(
                        BatchItemResult(
                            index=idx,
                            source_path=src,
                            output_path=conv_res.output_path,
                            status="succeeded",
                            message=msg,
                            source_size_bytes=conv_res.source_size_bytes,
                            output_size_bytes=conv_res.output_size_bytes,
                        )
                    )
            except Exception as exc:
                failed += 1
                msg = str(exc)
                if item_cb:
                    item_cb(idx, "Failed", msg, 0)
                results.append(
                    BatchItemResult(
                        index=idx,
                        source_path=src,
                        output_path=None,
                        status="failed",
                        message=msg,
                    )
                )

            if progress_cb and total > 0:
                pct = int(((idx + 1) / total) * 100)
                progress_cb(pct, f"Processed {idx + 1} / {total}")

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return BatchSummary(
            total=total,
            succeeded=succeeded,
            failed=failed,
            skipped=skipped,
            cancelled=cancelled,
            total_source_bytes=total_src,
            total_output_bytes=total_out,
            elapsed_ms=elapsed_ms,
            items=results,
        )
