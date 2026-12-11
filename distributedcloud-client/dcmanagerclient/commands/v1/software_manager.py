#
# Copyright (c) 2026 Wind River Systems, Inc.
#
# SPDX-License-Identifier: Apache-2.0
#

import os

from dcmanagerclient import exceptions
from dcmanagerclient.commands.v1 import base
from dcmanagerclient import utils

ISO_EXTENSION = ".iso"
SIG_EXTENSION = ".sig"
PATCH_EXTENSION = ".patch"
UPLOAD_EXTENSIONS = (ISO_EXTENSION, SIG_EXTENSION, PATCH_EXTENSION)


def _format(software_file=None):
    columns = ("file", "release_id", "sw_version", "type", "sig", "RR")

    if software_file:
        data = (
            software_file.file,
            software_file.release_id,
            software_file.sw_version,
            software_file.type,
            software_file.sig,
            software_file.reboot_required,
        )
    else:
        data = (tuple("<none>" for _ in range(len(columns))),)

    return columns, data


def _list_format(software_file=None):
    # The sw_version is the version of the release_id
    columns = ("release_id", "type", "RR")

    if software_file:
        data = (
            software_file.release_id,
            software_file.type,
            software_file.reboot_required,
        )
    else:
        data = (tuple("<none>" for _ in range(len(columns))),)

    return columns, data


def _validate_filenames(paths):
    """Validate the names of the files to upload before sending them.

    The same rules are applied by the API. Checking them here avoids sending
    a large ISO only to have the upload rejected because of a file name.
    """
    filenames = [os.path.basename(path) for path in paths]

    duplicates = sorted({name for name in filenames if filenames.count(name) > 1})
    if duplicates:
        raise exceptions.DCManagerClientException(
            f"Duplicate file names: {', '.join(duplicates)}"
        )

    # The dc-vault index separates its fields with spaces
    with_whitespace = [name for name in filenames if any(c.isspace() for c in name)]
    if with_whitespace:
        raise exceptions.DCManagerClientException(
            f"File names cannot contain spaces: {', '.join(with_whitespace)}. "
            "Rename the files before uploading them"
        )

    unsupported = [
        name
        for name in filenames
        if os.path.splitext(name)[1].lower() not in UPLOAD_EXTENSIONS
    ]
    if unsupported:
        raise exceptions.DCManagerClientException(
            f"Unsupported files: {', '.join(unsupported)}. Only ISO, SIG and "
            ".patch files can be uploaded"
        )

    names = set(filenames)
    for name in filenames:
        base_name, extension = os.path.splitext(name)
        extension = extension.lower()
        if extension == ISO_EXTENSION and base_name + SIG_EXTENSION not in names:
            raise exceptions.DCManagerClientException(
                f"The signature file {base_name}{SIG_EXTENSION} of {name} is missing"
            )
        if extension == SIG_EXTENSION and base_name + ISO_EXTENSION not in names:
            raise exceptions.DCManagerClientException(
                f"The ISO file {base_name}{ISO_EXTENSION} of {name} is missing"
            )


class SoftwareUpload(base.DCManagerLister):
    """Upload ISO/SIG and .patch files to the dc-vault.

    The files are stored in /opt/dc-vault/software/<YY.MM>/ and are only
    used to manage the subcloud software. An ISO is uploaded with its .sig
    file. A prepatched ISO requires the .patch file of the same release,
    in the same upload or already in the dc-vault. An uploaded ISO
    replaces the earlier ISO of its major release.
    """

    def _get_format_function(self):
        return _format

    def get_parser(self, prog_name):
        parser = super().get_parser(prog_name)

        self.add_argument(
            "files",
            metavar="<file>",
            nargs="+",
            help="ISO, SIG and .patch files to upload.",
        )

        self.add_argument(
            "--local",
            required=False,
            action="store_true",
            help=(
                "The files are on the active controller and are read from "
                "there, instead of being sent in the request."
            ),
        )
        return parser

    def _get_resources(self, parsed_args):
        software_manager = self.app.client_manager.software_manager

        # The file names are checked for both upload modes, so an invalid
        # upload is rejected before any file is sent
        _validate_filenames(parsed_args.files)

        # A local file is on the active controller, so it is only checked by
        # the API
        if not parsed_args.local:
            for path in parsed_args.files:
                if not os.path.isfile(path):
                    raise exceptions.DCManagerClientException(
                        f"File does not exist: {path}"
                    )

        try:
            return software_manager.software_upload(
                parsed_args.files, local=parsed_args.local
            )
        except Exception as exc:
            error_msg = "Unable to upload the software release files"
            return utils.raise_client_exception(error_msg, exc)


class SoftwareList(base.DCManagerLister):
    """List the ISO and .patch files of the dc-vault, sorted by sw_version.

    The files are listed from the dc-vault index of each major release,
    with their release and whether they require a reboot (RR).
    """

    def _get_format_function(self):
        return _list_format

    def get_parser(self, prog_name):
        parser = super().get_parser(prog_name)

        self.add_argument(
            "--release",
            metavar="<YY.MM>",
            required=False,
            help="Major release to list. All by default.",
        )
        return parser

    def _get_resources(self, parsed_args):
        software_manager = self.app.client_manager.software_manager
        try:
            return software_manager.software_list(parsed_args.release)
        except Exception as exc:
            error_msg = "Unable to list the software release files"
            return utils.raise_client_exception(error_msg, exc)
