"""Step 1: check that the three contracts fit together.

Nothing here is final. The source, controller and renderer below are
throwaway stand-ins, only to see data flow end to end:

    RampSource  ->  DemoController  ->  ConsoleRenderer

Run:  python -m tools.run_step1
"""

from core import PerformanceFrame, VisualAction, PerformanceSource, Controller, Renderer


class RampSource(PerformanceSource):
    """Arousal rises from -1 to +1 over 5 s; valence stays slightly negative."""

    @property
    def duration(self) -> float:
        return 5.0

    def read(self, t: float) -> PerformanceFrame:
        arousal = -1.0 + 2.0 * min(t / self.duration, 1.0)
        return PerformanceFrame(t=t, valence=-0.3, arousal=arousal, loudness=(arousal + 1) / 2)


class DemoController(Controller):
    """Two hard-wired mappings, just to see something move."""

    name = "demo"

    def act(self, frame: PerformanceFrame, current: VisualAction) -> VisualAction:
        return VisualAction(
            speed=(frame.arousal + 1) / 2,    # calmer -> slower
            palette=(frame.valence + 1) / 2,  # negative -> colder end
        ).clipped()


class ConsoleRenderer(Renderer):
    """Prints the action instead of drawing it."""

    def send(self, action: VisualAction, t: float) -> None:
        values = "  ".join(f"{k}={v:.2f}" for k, v in action.as_dict().items())
        print(f"t={t:4.1f}s  {values}")


def main() -> None:
    source, controller, renderer = RampSource(), DemoController(), ConsoleRenderer()
    fps = 30                     # renderer rate
    current = VisualAction()     # Z_0: neutral visual state

    for i in range(int(source.duration * fps) + 1):
        t = i / fps
        frame = source.read(t)
        current = controller.act(frame, current)
        if i % fps == 0:         # print once per second only
            renderer.send(current, t)
    renderer.close()


if __name__ == "__main__":
    main()