"""Exercise automated output without accessing the real system clipboard."""

from contextlib import ExitStack
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
if sys.platform in ("win32", "darwin"):
    import integration as h


@unittest.skipUnless(sys.platform in ("win32", "darwin"), "Desktop API")
class Output(unittest.TestCase):
    def setUp(self):
        self.original = (("destination", 1), 203)
        self.restore = Mock()
        self.report = Mock()
        self.live = Mock(return_value=True)
        self.out = "去芒市。"
        stack = ExitStack()
        self.addCleanup(stack.close)
        for func, result in (
            ("allowed", True),
            ("destination", self.original),
            ("focus", self.original[0]),
            ("modifiers_down", False),
            ("stage", self.restore),
            ("key_paste", True),
        ):
            setattr(
                self,
                func,
                stack.enter_context(patch.object(h, func, return_value=result)),
            )
        self.later = stack.enter_context(patch.object(h.wx, "CallLater"))

    def submit(self):
        h.insert(self.out, self.original, self.report, self.live)

    def test_once_and_restore(self):
        self.submit()
        self.key_paste.assert_called_once_with()
        self.stage.assert_called_once_with(self.out)
        self.later.assert_called_once_with(750, self.restore)

    def test_changed_clipboard_or_window(self):
        for target in ((self.original[0], 204), (None, 203), (("next", 2), 203)):
            self.destination.return_value = target
            self.submit()
        self.stage.assert_not_called()
        self.key_paste.assert_not_called()

    def test_changed_after_staging(self):
        self.focus.return_value = None
        self.submit()
        self.key_paste.assert_not_called()
        self.later.assert_called_once_with(750, self.restore)

    def test_cancelled_or_denied(self):
        self.live.return_value = False
        self.submit()
        self.live.return_value = True
        self.allowed.return_value = False
        self.submit()
        self.stage.assert_not_called()
        self.key_paste.assert_not_called()

    def test_complex_clipboard(self):
        self.stage.return_value = None
        self.submit()
        self.key_paste.assert_not_called()
        self.later.assert_not_called()

    def test_held_modifier_waits(self):
        self.modifiers_down.return_value = True
        self.submit()
        self.later.assert_called_once()
        h.insert(self.out, self.original, self.report, self.live, -1)
        self.stage.assert_not_called()
        self.key_paste.assert_not_called()

    def test_restore_scheduled_even_if_paste_fails(self):
        self.key_paste.side_effect = OSError()
        self.submit()
        self.later.assert_called_once_with(750, self.restore)


if __name__ == "__main__":
    unittest.main()
