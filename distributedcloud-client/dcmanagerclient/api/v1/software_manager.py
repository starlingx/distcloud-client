#
# Copyright (c) 2026 Wind River Systems, Inc.
#
# SPDX-License-Identifier: Apache-2.0
#

import contextlib
import json
import os
from urllib import parse

from requests_toolbelt import MultipartEncoder

from dcmanagerclient.api import base
from dcmanagerclient.api.base import get_json

BASE_URL = "/software/"


class SoftwareFile(base.Resource):
    resource_name = "software"

    def __init__(
        self, file, release_id, sw_version, file_type, sig, reboot_required=None
    ):
        self.file = file
        self.release_id = release_id
        self.sw_version = sw_version
        self.type = file_type
        self.sig = sig
        self.reboot_required = reboot_required


class SoftwareManager(base.ResourceManager):
    resource_class = SoftwareFile

    def _process_json_response(self, json_object):
        return [
            self.resource_class(
                entry.get("file"),
                entry.get("release_id"),
                entry.get("sw_version"),
                entry.get("type"),
                entry.get("sig"),
                entry.get("reboot_required"),
            )
            for entry in json_object.get("files", [])
        ]

    def _post(self, body, headers):
        resp = self.http_client.post(BASE_URL, body, headers=headers)
        if resp.status_code != 200:
            self._raise_api_exception(resp)
        return self._process_json_response(get_json(resp))

    def software_list(self, release=None):
        """List the release files of the dc-vault.

        :param release: major release (YY.MM) to list, or None for all
        """
        url = BASE_URL
        if release:
            url += "?" + parse.urlencode({"release": release})
        resp = self.http_client.get(url)
        if resp.status_code != 200:
            self._raise_api_exception(resp)
        return self._process_json_response(get_json(resp))

    def software_upload(self, files, local=False):
        """Upload release files to the dc-vault.

        :param files: list of ISO, SIG and .patch file paths
        :param local: the files are on the active controller and are read
            from there, instead of being sent in the request
        """
        if local:
            body = json.dumps({"local_files": [os.path.abspath(f) for f in files]})
            return self._post(body, {"content-type": "application/json"})

        with contextlib.ExitStack() as stack:
            # The files are streamed, so a large ISO is not loaded in memory
            fields = [
                (
                    "file",
                    (
                        os.path.basename(path),
                        stack.enter_context(open(path, "rb")),
                        "application/octet-stream",
                    ),
                )
                for path in files
            ]
            enc = MultipartEncoder(fields=fields)
            return self._post(enc, {"content-type": enc.content_type})
