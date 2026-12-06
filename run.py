"""Entry point PyInstaller — wrapper tanpa relative import."""
import sys

from app.launcher import main

sys.exit(main())
