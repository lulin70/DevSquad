"""Unit tests for the Dependabot label gate (parsing + comparison only)."""

from __future__ import annotations

import unittest

from scripts.check_dependabot_labels import (
    DEPENDABOT_DOC,
    declared_labels,
    missing_labels,
)


class DeclaredLabelsTests(unittest.TestCase):
    """The yml is the declaration source; parsing must cover every update block."""

    def test_01_live_dependabot_declares_labels(self) -> None:
        """Verify: the live config declares labels (otherwise the gate is vacuous)."""
        from pathlib import Path

        root = Path(__file__).resolve().parents[2]
        text = (root / DEPENDABOT_DOC).read_text(encoding="utf-8")
        declared = declared_labels(text)
        self.assertGreater(len(declared), 0)
        # The triage signal that went missing on PRs #102/#103 must be declared.
        for label in ("dependencies", "ci", "python", "review-required"):
            self.assertIn(label, declared)

    def test_02_labels_union_deduplicates_across_updates(self) -> None:
        """Verify: the same label in two update blocks appears once."""
        text = "\n".join(
            [
                "version: 2",
                "updates:",
                "  - package-ecosystem: pip",
                "    labels: [dependencies, python]",
                "  - package-ecosystem: github-actions",
                "    labels: [dependencies, ci]",
            ]
        )
        self.assertEqual(declared_labels(text), ["dependencies", "python", "ci"])

    def test_03_config_without_labels_yields_empty(self) -> None:
        """Verify: an update block without labels contributes nothing."""
        text = "\n".join(["version: 2", "updates:", "  - package-ecosystem: pip"])
        self.assertEqual(declared_labels(text), [])


class MissingLabelsTests(unittest.TestCase):
    """The comparison is declaration-order preserving and set-based."""

    def test_04_missing_are_reported_in_declaration_order(self) -> None:
        """Verify: absent labels come back in yml order, not set order."""
        declared = ["ci", "review-required", "python"]
        present = ["python", "ci"]
        self.assertEqual(missing_labels(declared, present), ["review-required"])

    def test_05_no_missing_returns_empty(self) -> None:
        """Verify: a fully present declaration passes cleanly."""
        self.assertEqual(missing_labels(["ci", "python"], ["python", "ci", "bug"]), [])


if __name__ == "__main__":
    unittest.main()
