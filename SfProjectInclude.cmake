#[[

This include file's purpose is a helper which is injected using cmake variables
'CMAKE_PROJECT_INCLUDE_BEFORE', 'CMAKE_PROJECT_TOP_LEVEL_INCLUDES' set
in preset include file 'inc/base-config-presets-inject.json'.

This is done by downloading the 'sf-cmake-lib.py' script which clones or extracts a
downloaded file into the mandatory 'cmake/lib' directory of the base repository.
It symlinks 'inc/base-config-presets-inject.json' to 'cmake/base-config-presets.json'
which is picked up by the 'CMakePreses.json' file in the project root.

]]

if (NOT DEFINED SfBase_FOUND)

	message(STATUS "Inject Before Project: ${CMAKE_CURRENT_LIST_FILE}")
	# Create cache variable accessible from every where to pass to a deferred call.
	set(SF_FINAL_INCLUDE_FILE "${CMAKE_CURRENT_LIST_FILE}" CACHE INTERNAL "Variable for holding the current file for deferred calling")
	# Append the cmake prefix path for finding our packages.
	list(APPEND CMAKE_PREFIX_PATH "${CMAKE_CURRENT_LIST_DIR}")
	# Package needed for Sf_GetGitTagVersion().
	find_package(SfBase CONFIG REQUIRED)
	# Package setting the correct tool chain according the host and SF_COMPILER.
	find_package(SfToolChain CONFIG REQUIRED)
	# Set 'SfBase_FOUND' to make the include file do the final part.
	cmake_language(DEFER DIRECTORY "${CMAKE_SOURCE_DIR}" CALL set SfBase_FOUND 3)
	# Make the project at the end include this script again.
	cmake_language(DEFER DIRECTORY "${CMAKE_SOURCE_DIR}" CALL include ${SF_FINAL_INCLUDE_FILE})
	# Get the Git versions from the source directory repository of any tag, annotated or not.
	Sf_GetGitTagVersion(_Versions "${CMAKE_SOURCE_DIR}" TRUE)
	# Report the found Git tag found version.
	Sf_ReportGitTagVersion("${_Versions}")
	# Split the list into separate values.
	list(GET _Versions 0 SF_GIT_TAG_VERSION)
	list(GET _Versions 1 SF_GIT_TAG_RC)
	list(GET _Versions 2 SF_GIT_TAG_COMMITS)
	# Convert the versions list to a string.
	Sf_VersionToString(SF_VERSION "${_Versions}")
	unset(_Versions)

elseif (SfBase_FOUND STREQUAL "1")

	message(STATUS "Inject After Project: ${CMAKE_CURRENT_LIST_FILE}")
	# Up the sentry value.
	set(SfBase_FOUND 2)

	# TODO: Should this not be set in the toolchain file.
	# Some how the project at this stage has not initialize required variables yet.
	if(NOT DEFINED WIN32)
		# Some how the project did not initialize this variable yet.
		if(CMAKE_SYSTEM_NAME STREQUAL "Windows")
			set(WIN32 1)
			set(LINUX 0)
		endif()
	endif()
	if(NOT DEFINED LINUX)
		if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
			set(LINUX 1)
		endif()
	endif()

	# Set the global cross-compiler emulator.
	Sf_SetCrosscompilingEmulator()

	# Add top target for displaying info on the compiled target where Sf_AddExifTarget() is called on.
	add_custom_target("exif" ALL)

	if (SF_BUILD_QT)
		# Get the Qt version from the 'build.ini' file or the ENVVAR 'SF_QT_VERSION' or finally the passed default.
		Sf_ReadIniValue(_Version "${CMAKE_SOURCE_DIR}/build.ini" "config" "qt-ver"
			ENVVAR "SF_QT_VERSION" DEFAULT "3.12.0")
		# Install/fetch the Qt Libraries when ENV{QT_VER_DIR} is not set.
		find_package(SfQtLibrary "${_Version}" CONFIG REQUIRED)
	endif ()
	# Only override the project version from the Git tag when the project when one is set and the git version is greater.
	if (NOT CMAKE_PROJECT_VERSION STREQUAL "" AND CMAKE_PROJECT_VERSION VERSION_LESS "${SF_GIT_TAG_VERSION}")
		Sf_SetProjectVersions("${SF_GIT_TAG_VERSION}" CURRENT TOP_LEVEL)
	endif ()

elseif (SfBase_FOUND STREQUAL "3")

	message(STATUS "Inject Final: ${CMAKE_CURRENT_LIST_FILE}")
	# Set sentry.
	set(SfBase_FOUND 3)

	# Show all information on the current toolchain and system and host.
	Sf_ToolChainInfo()
	# Get all declared targets.
	Sf_GetAllTargets(_targets "${CMAKE_SOURCE_DIR}" TRUE)
	# Apply the run path to the targets.
	Sf_SetRunPath(TARGETS ${_targets})
	# Apply flags.
	Sf_AutoFlagTargets(TARGETS ${_targets} NOTIFY)
	# Add doxygen project when SfDoxygen was found.
	if (NOT SfDoxygen_FOUND)
		find_package(SfDoxygen 1.16.1 CONFIG QUIET)
	endif ()
	if (SfDoxygen_FOUND)
		# Add the 'document' target using auto selected main page.
		Sf_AddDoxygenDocument("document" THEME
			# Include Markdown files recursively except for the root of the project.
			INCLUDE "*.md" "doc/*.md" "docs/*.md" "src/*.md"
			MAIN "*"
		)
	endif ()
	# Add package build config when not building coverage.
	if (CMAKE_BUILD_TYPE STREQUAL "Coverage")
		# Coverage report generator in the form af a test is added and executed last due to added dependencies.
		Sf_AddTestCoverageReport()
	else ()
		if (EXISTS "${SF_CPACK_PREPARE_FILE}")
			include("${SF_CPACK_PREPARE_FILE}")
		endif ()
	endif ()

endif ()
