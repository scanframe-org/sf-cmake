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


def set_preset_file_value(preset_file: str, preset_name: str, var_name: str, var_type: str, value: str| None) -> bool:
	"""Set a cache variable value in the preset file."""
	try:
		main.logger.info(f"# Modifying file: {os.path.basename(preset_file)}")
		with open(preset_file, "r", encoding="utf-8") as file:
			preset_data = main.json.load(file)
		qt_preset = next(
			(preset for preset in preset_data.get("configurePresets", []) if preset.get("name") == preset_name),
			None,
		)
		if qt_preset is None:
			raise ValueError(f"! Configure preset '{preset_name}' not found in '{preset_file}'.")
		cache_variables = qt_preset.setdefault("cacheVariables", {})
		main.logger.info(f"# Updating cache variable '{var_name}': {value}")
		if value is None:
			cache_variables.pop(var_name, None)
		else:
			cache_variable = cache_variables.get(var_name)
			if isinstance(cache_variable, dict):
				cache_variable["type"] = var_type
				cache_variable["value"] = value
			else:
				cache_variables[var_name] = {"type": var_type, "value": value}
		with open(preset_file, "w", encoding="utf-8") as file:
			main.json.dump(preset_data, file, indent="\t")
			file.write("\n")
	except Exception as ex:
		main.logger.info(f"! Failed to modify file: {os.path.basename(preset_file)}")
		main.logger.info(f"Error: {ex}")
		return False
	return True


class SubCommandProject(main.SubCommand):
	"""Subcommand handler for the 'demo' command."""

	def __init__(self):
		super().__init__("project")
		# Regex for parsing cache variable definitions.
		self.pattern = main.re.compile(r'^(?P<name>[A-Za-z_][A-Za-z0-9_]*):(?P<type>STRING|BOOL)(=(?P<value>.*))?$')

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
		parser.add_argument("-D", "--set-var", action="append", type=str, metavar="<value>", default=[],
			help="""Sets a preset cache variable and may be specified multiple times.
Examples:
  "MY_FLAG:BOOL=ON"
  "MY_TEXT:STRING=Hello world"
""")

	def handle(self, args, args_left, args_right):
		"""Handle the demo subcommand execution."""
		super().handle(args, args_left, args_right)
		# Needs to be called to have a preset file to change a value of.
		if args.embed:
			if not self.embed():
				return 1
		# When the environment variable 'SF_QT_VERSION' is set and not overridden.
		if not (args.qt or args.no_qt) and "SF_QT_VERSION" in main.RUN_ENV:
			# When not empty qt is required.
			if len(main.RUN_ENV["SF_QT_VERSION"]):
				args.qt = True
			else:
				args.no_qt = True
		# Restrict to one of the two options and skip it when both are set.
		if args.qt and args.no_qt:
			main.logger.error(": Cannot set both '--qt' and '--no-qt' options.")
		else:
			if args.qt or args.no_qt:
				qt_file = os.path.join(main.RUN_DIR, *main.CMAKE_LIB_SUBDIR, "inc", "qt-presets.json")
				set_preset_file_value(qt_file, ".qt", "SF_BUILD_QT", "BOOL", value = "ON" if args.qt else "OFF")
		# Iterate over the 'set_var' arguments.
		for value in args.set_var:
			if not self.set_cache_var(value):
				return 1
		return 0

	def set_cache_var(self, value: str) -> bool:
		"""
		Sets a CMake variable.
		"""
		dst = ["cmake", "base-config-presets.json"]
		dst_file = os.path.join(main.RUN_DIR, *dst)
		if not os.path.exists(dst_file):
			main.logger.error(f"! CMake file not found: {os.path.join(*dst)}")
			return False
		if match := self.pattern.fullmatch(value):
			set_preset_file_value(dst_file, ".base", match["name"], match["type"], match["value"])
			return True
		else:
			main.logger.error(f"! Invalid formatted variable value: {value}")
		return False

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
