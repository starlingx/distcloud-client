#
# Copyright (c) 2026 Wind River Systems, Inc.
#
# SPDX-License-Identifier: Apache-2.0
#

import json
import os
import shutil
import tempfile

import mock

from dcmanagerclient.api.v1 import software_manager as swm
from dcmanagerclient.commands.v1 import software_manager
from dcmanagerclient.exceptions import APIException
from dcmanagerclient.exceptions import DCManagerClientException
from dcmanagerclient.tests import base

ISO_FILE = swm.SoftwareFile(
    "starlingx-27.03.0.iso",
    "starlingx-27.03.0",
    "27.03.0",
    "ga-iso",
    "starlingx-27.03.0.sig",
    "Y",
)
PATCH_FILE = swm.SoftwareFile(
    "starlingx-27.03.1.patch", "starlingx-27.03.1", "27.03.1", "patch", "-", "N"
)


class TestCLISoftwareManagerV1(base.BaseCommandTest):
    def setUp(self):
        super().setUp()
        self.client = self.app.client_manager.software_manager
        self.tmp_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp_dir)

    def _create_file(self, name):
        path = os.path.join(self.tmp_dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write("content")
        return path

    def _assert_rejected(self, app_args, message):
        exception = self.assertRaises(
            DCManagerClientException,
            self.call,
            software_manager.SoftwareUpload,
            app_args=app_args,
        )

        self.assertIn(message, str(exception))
        self.client.software_upload.assert_not_called()

    def test_software_upload_iso_without_sig(self):
        iso = self._create_file("starlingx-27.03.0.iso")

        self._assert_rejected(
            [iso],
            "The signature file starlingx-27.03.0.sig of starlingx-27.03.0.iso "
            "is missing",
        )

    def test_software_upload_sig_without_iso(self):
        sig = self._create_file("starlingx-27.03.0.sig")

        self._assert_rejected(
            [sig],
            "The ISO file starlingx-27.03.0.iso of starlingx-27.03.0.sig is missing",
        )

    def test_software_upload_unsupported_file(self):
        txt = self._create_file("notes.txt")

        self._assert_rejected([txt], "Unsupported files: notes.txt")

    def test_software_upload_duplicate_file_names(self):
        patch = self._create_file("starlingx-27.03.1.patch")
        other_dir = tempfile.mkdtemp(dir=self.tmp_dir)
        other_patch = os.path.join(other_dir, "starlingx-27.03.1.patch")
        shutil.copyfile(patch, other_patch)

        self._assert_rejected(
            [patch, other_patch], "Duplicate file names: starlingx-27.03.1.patch"
        )

    def test_software_upload_file_name_with_space(self):
        patch = self._create_file("starlingx-27.03.1 (1).patch")

        self._assert_rejected(
            [patch], "File names cannot contain spaces: starlingx-27.03.1 (1).patch"
        )

    def test_software_upload_local_names_are_checked(self):
        # The names are checked even if the files are on the active controller
        self._assert_rejected(
            ["/home/sysadmin/starlingx-27.03.0.iso", "--local"],
            "The signature file starlingx-27.03.0.sig of starlingx-27.03.0.iso "
            "is missing",
        )

    def test_software_upload(self):
        self.client.software_upload.return_value = [ISO_FILE, PATCH_FILE]
        iso = self._create_file("starlingx-27.03.0.iso")
        sig = self._create_file("starlingx-27.03.0.sig")

        actual_call = self.call(software_manager.SoftwareUpload, app_args=[iso, sig])

        self.client.software_upload.assert_called_once_with([iso, sig], local=False)
        self.assertEqual(
            ("file", "release_id", "sw_version", "type", "sig", "RR"), actual_call[0]
        )
        self.assertEqual(
            [
                (
                    "starlingx-27.03.0.iso",
                    "starlingx-27.03.0",
                    "27.03.0",
                    "ga-iso",
                    "starlingx-27.03.0.sig",
                    "Y",
                ),
                (
                    "starlingx-27.03.1.patch",
                    "starlingx-27.03.1",
                    "27.03.1",
                    "patch",
                    "-",
                    "N",
                ),
            ],
            actual_call[1],
        )

    def test_software_upload_local(self):
        self.client.software_upload.return_value = [PATCH_FILE]

        self.call(
            software_manager.SoftwareUpload,
            app_args=["/home/sysadmin/starlingx-27.03.1.patch", "--local"],
        )

        # A local file is not checked on the client side
        self.client.software_upload.assert_called_once_with(
            ["/home/sysadmin/starlingx-27.03.1.patch"], local=True
        )

    def test_software_upload_missing_file(self):
        exception = self.assertRaises(
            DCManagerClientException,
            self.call,
            software_manager.SoftwareUpload,
            app_args=["/nonexistent/starlingx-27.03.1.patch"],
        )

        self.assertIn("File does not exist", str(exception))
        self.client.software_upload.assert_not_called()

    def test_software_upload_api_error(self):
        self.client.software_upload.side_effect = Exception("upload rule error")
        patch = self._create_file("starlingx-27.03.1.patch")

        exception = self.assertRaises(
            DCManagerClientException,
            self.call,
            software_manager.SoftwareUpload,
            app_args=[patch],
        )

        self.assertIn("upload rule error", str(exception))
        self.assertIn("Unable to upload the software release files", str(exception))

    def test_software_list(self):
        self.client.software_list.return_value = [ISO_FILE, PATCH_FILE]

        actual_call = self.call(software_manager.SoftwareList)

        self.client.software_list.assert_called_once_with(None)
        self.assertEqual(("release_id", "type", "RR"), actual_call[0])
        self.assertEqual(
            [
                (
                    "starlingx-27.03.0",
                    "ga-iso",
                    "Y",
                ),
                (
                    "starlingx-27.03.1",
                    "patch",
                    "N",
                ),
            ],
            actual_call[1],
        )

    def test_software_list_release(self):
        self.client.software_list.return_value = [PATCH_FILE]

        self.call(software_manager.SoftwareList, app_args=["--release", "27.03"])

        self.client.software_list.assert_called_once_with("27.03")

    def test_software_list_empty(self):
        self.client.software_list.return_value = []

        actual_call = self.call(software_manager.SoftwareList)

        self.assertEqual((("<none>",) * 3,), actual_call[1])

    def test_software_list_api_error(self):
        self.client.software_list.side_effect = Exception("invalid release")

        exception = self.assertRaises(
            DCManagerClientException,
            self.call,
            software_manager.SoftwareList,
            app_args=["--release", "27"],
        )

        self.assertIn("invalid release", str(exception))
        self.assertIn("Unable to list the software release files", str(exception))


class TestSoftwareManager(base.BaseClientTest):
    def setUp(self):
        super().setUp()
        self.http_client = mock.Mock()
        self.manager = swm.SoftwareManager(self.http_client)
        self.http_client.post.return_value = base.FakeResponse(
            200,
            json.dumps(
                {
                    "files": [
                        {
                            "file": "starlingx-27.03.1.patch",
                            "release_id": "starlingx-27.03.1",
                            "sw_version": "27.03.1",
                            "type": "patch",
                            "sig": "-",
                            "reboot_required": "N",
                        }
                    ]
                }
            ),
        )
        self.http_client.get.return_value = base.FakeResponse(
            200,
            json.dumps(
                {
                    "files": [
                        {
                            "file": "starlingx-27.03.0.iso",
                            "release_id": "starlingx-27.03.0",
                            "sw_version": "27.03.0",
                            "type": "ga-iso",
                            "sig": "starlingx-27.03.0.sig",
                            "reboot_required": "Y",
                        },
                        {
                            "file": "starlingx-27.03.1.patch",
                            "release_id": "starlingx-27.03.1",
                            "sw_version": "27.03.1",
                            "type": "patch",
                            "sig": "-",
                            "reboot_required": "N",
                        },
                    ]
                }
            ),
        )

    def _assert_result(self, result):
        self.assertEqual(1, len(result))
        self.assertEqual("starlingx-27.03.1.patch", result[0].file)
        self.assertEqual("starlingx-27.03.1", result[0].release_id)
        self.assertEqual("patch", result[0].type)
        self.assertEqual("N", result[0].reboot_required)

    def test_software_upload_local(self):
        result = self.manager.software_upload(
            ["/home/sysadmin/starlingx-27.03.1.patch"], local=True
        )

        self._assert_result(result)
        url, body = self.http_client.post.call_args[0]
        self.assertEqual(swm.BASE_URL, url)
        self.assertEqual(
            {"local_files": ["/home/sysadmin/starlingx-27.03.1.patch"]},
            json.loads(body),
        )

    def test_software_upload_multipart(self):
        tmp_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp_dir)
        path = os.path.join(tmp_dir, "starlingx-27.03.1.patch")
        with open(path, "w", encoding="utf-8") as f:
            f.write("content")

        result = self.manager.software_upload([path])

        self._assert_result(result)
        _, body = self.http_client.post.call_args[0]
        headers = self.http_client.post.call_args[1]["headers"]
        self.assertIn("multipart/form-data", headers["content-type"])
        self.assertEqual(
            [("file", "starlingx-27.03.1.patch")],
            [(name, value[0]) for name, value in body.fields],
        )

    def _assert_list_result(self, result):
        self.assertEqual(
            [("starlingx-27.03.0", "ga-iso", "Y"), ("starlingx-27.03.1", "patch", "N")],
            [(f.release_id, f.type, f.reboot_required) for f in result],
        )

    def test_software_list(self):
        result = self.manager.software_list()

        self._assert_list_result(result)
        self.http_client.get.assert_called_once_with(swm.BASE_URL)

    def test_software_list_release(self):
        result = self.manager.software_list("27.03")

        self._assert_list_result(result)
        self.http_client.get.assert_called_once_with(swm.BASE_URL + "?release=27.03")

    def test_software_list_api_error(self):
        self.http_client.get.return_value = base.FakeResponse(
            400,
            b"<html><body><h1>400 Bad Request</h1>"
            b"Invalid release 27, expected a major release (YY.MM)</body></html>",
        )

        exception = self.assertRaises(APIException, self.manager.software_list, "27")

        self.assertIn("Invalid release 27", str(exception))
