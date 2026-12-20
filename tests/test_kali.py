import unittest
import subprocess
from unittest.mock import patch

from fjr import kali


class KaliContainerTests(unittest.TestCase):
    @patch("fjr.kali._run")
    @patch("fjr.kali._image_exists", return_value=True)
    @patch("fjr.kali._container_exists", return_value=False)
    @patch("fjr.kali._starter_tools_installed", return_value=True)
    def test_creates_unprivileged_container_without_host_mounts(self, _tools, _exists, _image, run):
        kali._prepare_container("podman")
        command = run.call_args.args[0]
        self.assertEqual(command[:4], ["podman", "run", "-d", "--name"])
        self.assertIn("--security-opt=no-new-privileges", command)
        self.assertIn(kali.IMAGE, command)
        self.assertIn("sudo", kali.STARTER_PACKAGES)
        self.assertNotIn("--privileged", command)
        self.assertNotIn("-v", command)
        self.assertIn("--network", command)
        self.assertIn("host", command)

    @patch("fjr.kali._run")
    @patch("fjr.kali._container_running", return_value=False)
    @patch("fjr.kali._container_exists", return_value=True)
    @patch("fjr.kali._starter_tools_installed", return_value=True)
    def test_restarts_existing_stopped_container(self, _tools, _exists, _running, run):
        kali._prepare_container("podman")
        self.assertEqual(run.call_args.args[0], ["podman", "start", "fjr-kali"])

    @patch("fjr.kali.input", return_value="")
    @patch("fjr.kali.subprocess.run", return_value=subprocess.CompletedProcess([], 0))
    @patch("fjr.kali._prepare_locked", return_value="podman")
    @patch("fjr.kali.config.ensure_user_dirs")
    def test_shell_gets_network_capabilities_for_kali_tools(self, _dirs, _prepare, run, _input):
        kali.open_shell()
        self.assertEqual(run.call_args.args[0], [
            "podman", "exec", "--privileged", "-it", "fjr-kali",
            "env", f"PATH={kali.KALI_PATH}", "/bin/bash", "-i"
        ])


if __name__ == "__main__":
    unittest.main()
