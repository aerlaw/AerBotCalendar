# -*- coding: utf-8 -*-

import logging
import sys


def setup_logging(level: str = "INFO") -> None:
	lvl = getattr(logging, level.upper(), logging.INFO)
	fmt = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
	handler = logging.StreamHandler(sys.stdout)
	handler = logging.FileHandler("bot.log", encoding="utf-8")
	handler.setFormatter(logging.Formatter(fmt))
	root = logging.getLogger()
	root.setLevel(lvl)
	root.handlers.clear()
	root.addHandler(handler)