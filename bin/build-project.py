#!/usr/bin/env python3
# coding=utf-8
"""
Project subcommand for build.py.
"""

import sys
import argparse
import os
import shutil

# Use the already-loaded 'build' module from sys.modules to avoid re-importing
# the module-level code (which would create a second config and separate registry).
# When run as './build.py', the module key is '__main__', not 'build'.
build_module = sys.modules.get("build") or sys.modules.get("__main__")
if build_module is None:
	raise ImportError(
		"build-qtdesign requires 'build' to be imported first. "
		"This module should only be loaded via _load_subcommand_modules()."
	)
# Fake import to trick IDE.
if build_module is None:
	import build as main
else:
	main = build_module


def set_preset_file_value(preset_file: str, preset_name: str, cache_variable: str, value: str) -> None:
	"""Set a cache variable value in the preset file."""
	main.logger.info(f"# Modifying file: {os.path.basename(preset_file)}")
	with open(preset_file, "r", encoding="utf-8") as file:
		preset_data = main.json.load(file)
	qt_preset = next(
		(preset for preset in preset_data.get("configurePresets", []) if preset.get("name") == preset_name),
		None,
	)
	if qt_preset is None:
		raise ValueError(f"Configure preset '.qt' not found in '{preset_file}'.")
	cache_variables = qt_preset.setdefault("cacheVariables", {})
	main.logger.info(f"# Updating cache variable: {cache_variable} = {value}")
	if isinstance(cache_variables.get(cache_variable), dict):
		cache_variables[cache_variable]["value"] = value
	else:
		cache_variables[cache_variable] = value
	with open(preset_file, "w", encoding="utf-8") as file:
		main.json.dump(preset_data, file, indent="\t")
		file.write("\n")


def set_qt_preset_value(cache_variable: str, value: str) -> None:
	"""Set a cache variable value in the '.qt' configure preset."""
	file = os.path.join(main.RUN_DIR, *main.CMAKE_LIB_SUBDIR, "inc", "qt-presets.json")
	name: str = ".qt"
	set_preset_file_value(file, name, cache_variable, value)


class SubCommandProject(main.SubCommand):
	"""Subcommand handler for the 'demo' command."""

	def __init__(self):
		super().__init__("project")

	def create_parser(self, subparsers):
		"""Create the parser for the demo subcommand."""
		self.parser = subparsers.add_parser(
			self.command,
			aliases=self.aliases,
			add_help=False,
			formatter_class=argparse.RawTextHelpFormatter,
			help="Project subcommand.",
			description="A module for embedding this repository as a helper into an existing project."
		)
		if self.parser is None:
			raise ValueError("Parser cannot be None")
		return self.parser

	def options(self, parser):
		"""Add options to the demo subcommand parser."""
		super().options(parser)
		parser.add_argument("--embed", action="store_true",
			help="Create all symlinks and copy file needed for to fully use this repository.")
		parser.add_argument("--no-qt", action="store_true",
			help="Sets cmake cache variable 'SF_BUILD_QT' to OFF in the Qt preset file.")
		parser.add_argument("--qt", action="store_true",
			help="Sets cmake cache variable 'SF_BUILD_QT' to ON in the Qt preset file.")

	def handle(self, args, args_left, args_right):
		"""Handle the demo subcommand execution."""
		super().handle(args, args_left, args_right)
		#
		if args.qt:
			set_qt_preset_value("SF_BUILD_QT", "ON")
		elif args.no_qt:
			set_qt_preset_value("SF_BUILD_QT", "OFF")
		#
		if args.embed:
			if not self.embed():
				return 1
		return 0

	def embed(self) -> bool:
		"""
		Creates symlinks and copies files to embed this repository into an existing project or repository.
		"""
		dir_cmake_lib = str(os.path.join(*([main.RUN_DIR] + main.CMAKE_LIB_SUBDIR)))
		dir_tpl = os.path.join(main.RUN_DIR, dir_cmake_lib, "tpl")
		# Template files and their destinations.
		tpl_files: list[tuple[list[str], list[str]]]
		tpl_files = [
			([dir_tpl, "root", "CMakeUserPresets.json"], ["CMakeUserPresets.json"])
		]
		# Add some files if not running in a pipeline
		if not self.is_pipeline:
			tpl_files += [
				([dir_tpl, "root", "default.clang-format"], [".clang-format"]),
				([dir_tpl, "root", "default.cmake-format.yaml"], [".cmake-format.yaml"]),
				([dir_tpl, "root", "default.gitignore"], [".gitignore"]),
				([dir_tpl, "root", "git-pre-commit-hook.sh"], [".git", "hooks", "pre-commit"])
			]
		# Assemble the files to be symlinked.
		symlink_files: list[tuple[list[str], list[str]]]
		symlink_files = [
			([dir_tpl, "root", "CMakePresets.json"], ["CMakePresets.json"]),
			# Use the injection configuration so nothing has to change in the cmake project.
			([dir_cmake_lib, "inc", "base-config-presets-inject.json"], ["cmake", "base-config-presets.json"])
		]
		# Add some files if not running in a pipeline
		if not self.is_pipeline:
			symlink_files += [
				([dir_cmake_lib, "bin", "check-format.sh"], ["check-format.sh"]),
				([dir_cmake_lib, "bin", "cmake-format.sh"], ["cmake-format.sh"])
			]
		# Iterate through all the files with their final destinations.
		for entry in tpl_files:
			# From the source filepath.
			src_file = os.path.join(*entry[0])
			# Form the actual destination filepath.
			dst_file = os.path.join(main.RUN_DIR, *entry[1])
			# Check if the destination file already exists and skip it if it does.
			if os.path.exists(dst_file):
				main.logger.info(f"# Skipping existing: {os.path.join(*entry[1])}")
			else:
				main.logger.info(f"# Copying: {entry[0]} > {os.path.join(*entry[1])}")
				if not main.DEBUG_FLAG:
					# Ignore if the source file does not exist.
					if len(src_file) > 0:
						if os.path.isfile(src_file):
							try:
								shutil.copy(src_file, dst_file)
							except Exception as ex:
								main.logger.error(f"! Error copying file: {src_file} > {dst_file}. Error: {str(ex)}")
						else:
							main.logger.warning(f": Missing source file: {src_file}")
				else:
					main.logger.debug(f"~ Not copying file '{src_file}'")
		# Iterate through all the files with their final destinations.
		for entry in symlink_files:
			# From the source filepath.
			src_file = os.path.join(dir_cmake_lib, *entry[0])
			# Form the actual destination filepath.
			dst_subdir = os.path.join(*entry[1][:1]) if len(entry[1]) > 1 else ""
			dst_file = os.path.join(main.RUN_DIR, *entry[1])
			# Check if the directory exists.
			dst_dir = os.path.join(main.RUN_DIR, dst_subdir)
			if not os.path.exists(dst_dir):
				main.logger.info(f"# Skipping, destination directory does not exist: {dst_subdir}")
				continue
			# Check if the destination file already exists and skip it if it does.
			if os.path.exists(dst_file):
				main.logger.info(f"# Skipping existing: {os.path.join(*entry[1])}")
				continue
			main.logger.info(f"# Symlink file: '{entry[0]}' > '{os.path.join(*entry[1])}'.")
			if not main.DEBUG_FLAG:
				# Ignore if the source file does not exist.
				if len(src_file) > 0:
					if os.path.isfile(src_file):
						try:
							os.symlink(os.path.relpath(src_file, os.path.dirname(dst_file)), dst_file)
						except Exception as ex:
							main.logger.error(f"! Error creating symlink: {src_file} > {dst_file}. Error: {str(ex)}")
					else:
						main.logger.warning(f": Missing source file: {src_file}")
			else:
				main.logger.debug(f"~ Not creating symlink to: {src_file}")
		return True


# Register the subcommand when the module is imported
SubCommandProject().register()
