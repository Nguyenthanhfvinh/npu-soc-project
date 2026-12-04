"""Resume a verified contiguous prefix of the tracked mutation campaign."""
import sys

from mutate import main


if __name__ == "__main__":
    sys.argv.append("--resume")
    sys.exit(main())
