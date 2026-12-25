import sys

from fred_desk.app import FredDeskApp
from fred_desk.fear_greed import run_fear_greed
from fred_desk.snapshot import run_snapshot


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] in {"snapshot", "--snapshot"}:
        raise SystemExit(run_snapshot())
    if len(sys.argv) > 1 and sys.argv[1] in {"fear-greed", "--fear-greed"}:
        raise SystemExit(run_fear_greed())
    FredDeskApp().run()


if __name__ == "__main__":
    main()
