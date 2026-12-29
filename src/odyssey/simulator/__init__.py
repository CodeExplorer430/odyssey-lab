"""Educational malware behavior simulator (strictly sandbox-confined)."""

from odyssey.simulator.artifacts import seed_sample_files
from odyssey.simulator.engine import OdysseySimulator

__all__ = ["OdysseySimulator", "seed_sample_files"]
