"""Benchmark Stage 1 OCR (CER/WER/Exact Match), latency, and FAR/FRR/ACER (Stage 1.4/1.5)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> None:
    """Run quantitative evaluation across synthetic test sets."""
    raise NotImplementedError("Implemented in Stage 1.4 / 1.5")


if __name__ == "__main__":
    main()
