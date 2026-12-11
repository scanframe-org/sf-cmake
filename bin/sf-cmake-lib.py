#!/usr/bin/env python3
# coding=utf-8
"""
Library Installer and Extractor

Installs the cmake-lib repository into the 'cmake/lib' directory
at a specified tag (defaults to 'latest').
"""

from __future__ import annotations
import sys

sys.dont_write_bytecode = True
import argparse
from typing import List, Any, Dict, Optional
import subprocess
import os
import urllib.request
from pathlib import Path, PurePosixPath
import tarfile

# Default repository URL and tag
DEFAULT_TAG: str = "latest"
SCRIPT_DIR: str = os.path.dirname(os.path.abspath(__file__))
TARGET_DIR: Path = Path("cmake/lib")
REPO_URL: Dict[str, str] = {
	"github": "https://github.com/scanframe-org/sf-cmake.git",
	"gitlab": "https://git.scanframe.com/library/cmake-lib.git",
	"site": ""
}
REPO_DL_ZIP: Dict[str, str] = {
	"github": "https://codeload.github.com/scanframe-org/sf-cmake/tar.gz/refs/tags/$$",
	"gitlab": "https://git.scanframe.com/library/cmake-lib/-/archive/$$/cmake-lib-$$.tar.gz",
	"site": "https://app.scanframe.com/export/cmake-lib.tar.gz"
}


def do_clone(args: argparse.Namespace) -> int:
	"""Clone the repository if the target directory does not yet exist."""
	clone_url = REPO_URL[args.source]
	if not len(clone_url):
		print(f"Cloning with '{args.source}' source not possible!")
		return 1
	# Check if the destination directory exists.
	if TARGET_DIR.exists():
		print(f"Directory '{TARGET_DIR}' already exists, cloning skipped.")
		return 0
	# Create parent directory if needed
	TARGET_DIR.parent.mkdir(parents=True, exist_ok=True)
	# Clone the repository at the specified tag
	print(f"Cloning {clone_url} at tag {args.tag} into {TARGET_DIR}...")
	result = subprocess.run(
		["git", "clone", "--branch", args.tag, "--single-branch", clone_url, str(TARGET_DIR)],
		capture_output=True,
		text=True,
	)
	if result.returncode != 0:
		print(f"Error: git clone failed.\n{result.stderr}", file=sys.stderr)
		return result.returncode
	print(f"Successfully cloned cmake-lib at tag {args.tag}.")
	return 0


def do_extract(args: argparse.Namespace) -> int:
	"""Download a tar.gz archive from GitHub and extract it into the target directory."""
	if TARGET_DIR.exists():
		print(f"Directory '{TARGET_DIR}' already exists, extraction skipped.")
		return 0
	# Build the GitHub tar.gz URL from the repo URL and tag.
	tar_url = REPO_DL_ZIP[args.source].replace("$$", args.tag)
	print(f"Downloading from URL:{tar_url}")
	# Create parent directory if needed
	TARGET_DIR.parent.mkdir(parents=True, exist_ok=True)
	# Download the tar.gz file
	tar_path = TARGET_DIR.parent / f"sf-cmake-lib-{args.tag}.tar.gz"
	print(f"Downloading to: {tar_path}")
	try:
		urllib.request.urlretrieve(tar_url, str(tar_path))
	except Exception as ex:
		print(f"Error: Failed to download file: {ex}", file=sys.stderr)
		return 1
	# Extract the tar.gz file
	print(f"Extracting to: {TARGET_DIR}")
	try:
		with tarfile.open(tar_path, "r:gz") as tf:
			members = tf.getmembers()
			root_dirs = set()
			extract_members = []
			for member in members:
				member_path = PurePosixPath(member.name)
				if member_path.is_absolute() or ".." in member_path.parts:
					raise ValueError(f"Invalid archive member path '{member.name}'.")
				if not member_path.parts:
					continue
				root_dirs.add(member_path.parts[0])
				if len(member_path.parts) == 1:
					if not member.isdir():
						raise ValueError(f"Archive root '{member.name}' is not a directory.")
					continue
				else:
					member.name = str(PurePosixPath(*member_path.parts[1:]))
				extract_members.append(member)
			if len(root_dirs) != 1:
				raise ValueError("Archive must contain exactly one top-level directory.")
			TARGET_DIR.mkdir(parents=True, exist_ok=True)
			tf.extractall(TARGET_DIR, members=extract_members)
	except Exception as ex:
		print(f"Error: Failed to extract tar.gz file: {ex}", file=sys.stderr)
		tar_path.unlink(missing_ok=True)
		return 1
	# Clean up the tar.gz file
	tar_path.unlink()
	print(f"Successfully extracted cmake-lib at tag '{args.tag}'.")
	return 0


# Create symlink to build.py in project root
def do_create_symlink() -> int:
	"""Create a symlink from the project root to cmake/lib/bin/build.py.
	If the symlink already exists and points to the correct target, treat it as success.
	"""
	build_py_target = TARGET_DIR / "bin" / "build.py"
	symlink_path = Path("build.py")
	if not build_py_target.exists():
		print(f"Error: Target '{build_py_target}' does not exist. Cannot create symlink.", file=sys.stderr)
		return 1
	# Check if symlink already exists and points to the correct target
	if symlink_path.is_symlink():
		try:
			if symlink_path.resolve() == build_py_target.resolve():
				print(f"Symlink 'build.py' already exists and is valid.")
				return 0
		except OSError:
			pass
	# Remove existing symlink or file if present
	if symlink_path.exists() or symlink_path.is_symlink():
		symlink_path.unlink()
	symlink_path.symlink_to(build_py_target)
	print(f"Created symlink 'build.py' at '{build_py_target}'.")
	return 0


def split_arguments(arguments: List[str], split_arg: str = "--") -> tuple[List[str], List[str]]:
	"""
	Splits the arguments in a left and right
	:param arguments:
	:param split_arg:
	"""
	# Get the separator index of an argument.
	arg_sep_idx = arguments.index(split_arg) if split_arg in arguments else -1
	args_left = arguments[:arg_sep_idx] if arg_sep_idx >= 0 else arguments
	args_right = arguments[arg_sep_idx + 1:] if len(arguments) > arg_sep_idx >= 0 else []
	return args_left, args_right


# Main entry point
def main() -> int:
	"""
	Main entry point
	"""
	script_name = os.path.basename(__file__)
	# Parser instance for reuse
	parser = argparse.ArgumentParser(
		description="Use the sf-cmake library repository at a specific tag.",
		formatter_class=argparse.RawTextHelpFormatter
	)
	parser.add_argument("-c", "--clone", action="store_true",
		help="Use cloning instead of extraction for the repository.",
	)
	parser.add_argument("-t", "--tag", metavar="<tag>", default=DEFAULT_TAG,
		help=f"Repository tag to clone (default: {DEFAULT_TAG}).",
	)
	parser.add_argument("-s", "--source", type=str, default="github", metavar="<source>",
		choices=["site", "github", "gitlab"],
		help="""Source to clone or extract:
  github - GitHub (https://git.scanframe.com/library/cmake-lib).
  gitlab - Private GitLab (https://codeload.github.com/scanframe-org/sf-cmake).
  site   - Website export directory (https://app.scanframe.com/export/cmake-lib.zip).
""")
	parser.epilog = f"""
  Arguments passed after '--' is passed to a call to 'build.py project <args>'.

  Examples for installing the 'cmake/lib' library and some symlinks:
    {script_name} -- --embed --no-qt
    {script_name} --source site -- --embed --qt
	"""
	# Strip other first argument which is the script itself.
	arguments = sys.argv[1:]
	args_left, args_right = split_arguments(arguments)
	args = parser.parse_args(args_left)
	# Show help if no action flag is provided
	if not arguments:
		parser.print_help()
		return 0
	# Extract by default if not already present.
	if rc := (do_clone(args) if args.clone else do_extract(args)) != 0:
		return rc
	if rc := do_create_symlink():
		return rc
	# Run 'build.py project'.
	is_pipeline: bool = os.environ.get("CI", "false") == "true"
	script: str = os.path.join(SCRIPT_DIR, "build.py")
	cmd: List[str] = [sys.executable, "-u", script, "project"] + args_right
	# The output seems not visible in the pipeline.
	proc: subprocess.CompletedProcess = subprocess.run(cmd, capture_output=is_pipeline, text=True)
	if is_pipeline:
		print(proc.stderr + proc.stdout)
	if proc.returncode:
		print(f"Error: {proc.stderr}")
	return proc.returncode


if __name__ == "__main__":
	sys.exit(main())
