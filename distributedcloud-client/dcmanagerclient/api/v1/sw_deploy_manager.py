#
# Copyright (c) 2024-2026 Wind River Systems, Inc.
#
# SPDX-License-Identifier: Apache-2.0
#

from dcmanagerclient.api.v1.sw_update_manager import SwUpdateManager

SW_UPDATE_TYPE_USM = "sw-deploy"


class SwDeployManager(SwUpdateManager):
    def __init__(self, http_client):
        super().__init__(
            http_client,
            update_type=SW_UPDATE_TYPE_USM,
            extra_args=[
                "cleanup",
                "delete",
                "kube_upgrade",
                "release_id",
                "metapackage_overrides",
                "pre_upgrade_deploy",
                "rollback",
                "snapshot",
                "sysadmin_password",
                "with_prestage",
            ],
        )
