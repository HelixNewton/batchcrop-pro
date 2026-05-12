#!/usr/bin/env python3
"""BatchCrop Pro – graphical entry point."""

import sys
import multiprocessing


def main():
    # Required on Linux with ProcessPoolExecutor
    multiprocessing.set_start_method("spawn", force=True)

    from batchcrop_pro.app import run
    sys.exit(run())


if __name__ == "__main__":
    main()
