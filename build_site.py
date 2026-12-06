"""Stage the prepared public site for the GitHub Pages workflow."""
from argparse import ArgumentParser
from pathlib import Path
from shutil import copytree

parser = ArgumentParser(description=__doc__)
parser.add_argument("--output", required=True, type=Path)
args = parser.parse_args()
copytree(Path(__file__).resolve().parent / "published", args.output)
