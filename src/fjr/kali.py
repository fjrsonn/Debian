"""Rootless-container Kali workspace shared by the profile's two tmux panes."""
from __future__ import annotations

import fcntl
import shutil
import subprocess
from pathlib import Path

from . import config

IMAGE = "docker.io/kalilinux/kali-rolling"
CONTAINER = "fjr-kali"
RADIO_CONTAINER = "fjr-kali-radio"
PRESERVED_IMAGE = "localhost/fjr-kali-preserved:latest"
STARTER_MARKER = "/var/lib/fjr/starter-tools-v4"
RADIO_MARKER = "/var/lib/fjr/radio-tools-v1"
KALI_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
STARTER_PACKAGES = [
    "ca-certificates", "curl", "dnsutils", "git", "iproute2", "iputils-ping",
    "aircrack-ng", "bettercap", "iw", "kmod", "nano", "net-tools", "netcat-openbsd",
    "nmap", "procps", "python3", "rfkill", "sudo",
    "tcpdump", "traceroute", "wget",
]
IPCONFIG_SCRIPT = '''#!/bin/sh
if [ "${1-}" = "/all" ]; then
    exec ip -details address show
fi
exec ip -br address show "$@"
'''


class KaliError(RuntimeError):
    pass


def _run(
    args: list[str], *, check: bool = True, input_text: str | None = None
) -> subprocess.CompletedProcess:
    result = subprocess.run(args, text=True, capture_output=True, input=input_text)
    if check and result.returncode:
        message = result.stderr.strip() or result.stdout.strip() or "comando terminou com erro"
        raise KaliError(message)
    return result


def _admin_run(args: list[str], *, check: bool = True) -> subprocess.CompletedProcess:
    """Run rootful Podman operations; sudo prompts in the active tmux pane."""
    return _run(["sudo", "podman", *args], check=check)


def _install_ipconfig(runtime: str, container: str = CONTAINER, *, admin: bool = False) -> None:
    command = ["exec", "-i", container, "sh", "-c",
               "cat > /usr/local/bin/ipconfig && chmod 0755 /usr/local/bin/ipconfig"]
    args = ["sudo", "podman", *command] if admin else [runtime, *command]
    _run(args, input_text=IPCONFIG_SCRIPT)


def _runtime() -> str:
    if shutil.which("podman"):
        return "podman"
    if shutil.which("docker"):
        return "docker"
    if input("Podman/Docker nao instalado. Instalar Podman pelo apt agora? [s/N] ").strip().lower() not in ("s", "sim"):
        raise KaliError("Kali precisa de Podman ou Docker. Instale Podman e abra este perfil novamente.")
    if not shutil.which("apt-get"):
        raise KaliError("apt-get nao encontrado; instale Podman manualmente.")
    if _run(["sudo", "apt-get", "update"], check=False).returncode or _run(
        ["sudo", "apt-get", "install", "-y", "podman"], check=False
    ).returncode:
        raise KaliError("Falha ao instalar Podman. Confira a conexao e as permissoes sudo.")
    if not shutil.which("podman"):
        raise KaliError("Podman nao apareceu no PATH apos a instalacao.")
    return "podman"


def _image_exists(runtime: str) -> bool:
    args = [runtime, "image", "exists", IMAGE] if runtime == "podman" else [runtime, "image", "inspect", IMAGE]
    return _run(args, check=False).returncode == 0


def _container_exists(runtime: str) -> bool:
    args = [runtime, "container", "exists", CONTAINER] if runtime == "podman" else [runtime, "container", "inspect", CONTAINER]
    return _run(args, check=False).returncode == 0


def _container_running(runtime: str) -> bool:
    result = _run([runtime, "inspect", "--format", "{{.State.Running}}", CONTAINER], check=False)
    return result.returncode == 0 and result.stdout.strip().lower() == "true"


def _container_network_mode(runtime: str) -> str:
    result = _run([runtime, "inspect", "--format", "{{.HostConfig.NetworkMode}}", CONTAINER])
    return result.stdout.strip()


def _enable_host_network(runtime: str) -> None:
    """Expose the host wireless interface to Kali while retaining container files."""
    mode = _container_network_mode(runtime)
    if mode == "host":
        return
    print("Habilitando acesso do Kali a interface Wi-Fi do Debian...")
    # A container's network namespace cannot be changed in place. Save its
    # filesystem as an image before recreating it with the host network namespace.
    _run([runtime, "commit", "--pause=false", CONTAINER, PRESERVED_IMAGE])
    _run([runtime, "rm", "-f", CONTAINER])
    _run([runtime, "run", "-d", "--name", CONTAINER, "--hostname", CONTAINER,
          "--add-host", f"{CONTAINER}:127.0.1.1", "--network", "host",
          "--security-opt=no-new-privileges",
          PRESERVED_IMAGE, "sleep", "infinity"])


def _starter_tools_installed(runtime: str) -> bool:
    result = _run([runtime, "exec", CONTAINER, "test", "-f", STARTER_MARKER], check=False)
    return result.returncode == 0


def _install_starter_tools(runtime: str) -> None:
    if _starter_tools_installed(runtime):
        _install_ipconfig(runtime)
        return
    print("A imagem Kali base vem sem as ferramentas comuns de terminal.")
    answer = input("Instalar o conjunto inicial (ip, ping, nmap, DNS, Git, Python e utilitarios)? [S/n] ").strip().lower()
    if answer not in ("", "s", "sim"):
        print("Ferramentas nao instaladas. Voce pode instalar depois com apt dentro do Kali.")
        _install_ipconfig(runtime)
        return
    print("Atualizando indices e instalando ferramentas iniciais dentro do contêiner...")
    _run([runtime, "exec", "-e", "DEBIAN_FRONTEND=noninteractive", CONTAINER, "apt-get", "update"])
    _run([runtime, "exec", "-e", "DEBIAN_FRONTEND=noninteractive", CONTAINER,
          "apt-get", "install", "-y", "--no-install-recommends", *STARTER_PACKAGES])
    _run([runtime, "exec", CONTAINER, "mkdir", "-p", "/var/lib/fjr"])
    _run([runtime, "exec", CONTAINER, "touch", STARTER_MARKER])
    _install_ipconfig(runtime)


def _prepare_radio_container() -> None:
    auth = subprocess.run(["sudo", "-v"], text=True)
    if auth.returncode:
        raise KaliError("Nao foi possivel validar sudo. Confira se sua conta pode usar sudo no Debian.")
    exists = _admin_run(["container", "exists", RADIO_CONTAINER], check=False).returncode == 0
    if not exists:
        image_exists = _admin_run(["image", "exists", IMAGE], check=False).returncode == 0
        if not image_exists:
            print(f"Baixando {IMAGE} para o Podman administrador...")
            _admin_run(["pull", IMAGE])
        print("Criando Kali Wi-Fi com controle de rede para iw e Bettercap...")
        _admin_run([
            "run", "-d", "--name", RADIO_CONTAINER, "--hostname", RADIO_CONTAINER,
            "--add-host", f"{RADIO_CONTAINER}:127.0.1.1",
            "--network", "host", "--cap-add=NET_ADMIN", "--cap-add=NET_RAW",
            "--security-opt=no-new-privileges", IMAGE, "sleep", "infinity",
        ])
    else:
        running = _admin_run(
            ["inspect", "--format", "{{.State.Running}}", RADIO_CONTAINER]
        ).stdout.strip().lower() == "true"
        if not running:
            _admin_run(["start", RADIO_CONTAINER])

    installed = _admin_run(
        ["exec", RADIO_CONTAINER, "test", "-f", RADIO_MARKER], check=False
    ).returncode == 0
    if not installed:
        print("Instalando ferramentas Kali, iw e Bettercap...")
        _admin_run(["exec", "-e", "DEBIAN_FRONTEND=noninteractive", RADIO_CONTAINER,
                    "apt-get", "update"])
        _admin_run(["exec", "-e", "DEBIAN_FRONTEND=noninteractive", RADIO_CONTAINER,
                    "apt-get", "install", "-y", "--no-install-recommends", *STARTER_PACKAGES])
        _admin_run(["exec", RADIO_CONTAINER, "mkdir", "-p", "/var/lib/fjr"])
        _admin_run(["exec", RADIO_CONTAINER, "touch", RADIO_MARKER])
    _install_ipconfig("podman", RADIO_CONTAINER, admin=True)


def open_radio_shell() -> None:
    """Open a rootful, capability-limited Kali shell for local Wi-Fi control."""
    config.ensure_user_dirs()
    lock_path = config.data_dir() / "kali" / "radio-setup.lock"
    lock_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with lock_path.open("w", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        consent_path = config.config_dir() / "kali-radio-enabled"
        if not consent_path.exists():
            answer = input(
                "Kali Wi-Fi compartilha a rede do host e recebe NET_ADMIN/NET_RAW. "
                "Alterar a placa pode desconectar o Wi-Fi atual. Continuar? [s/N] "
            ).strip().lower()
            if answer not in ("s", "sim"):
                raise KaliError(
                    "Inicializacao Kali Wi-Fi cancelada; o perfil Kali comum continua disponivel."
                )
            consent_path.write_text("enabled\n", encoding="utf-8")
            consent_path.chmod(0o600)
        else:
            print("Kali Wi-Fi: rede do host compartilhada; operações de rádio podem interromper a conexão.")
        _prepare_radio_container()
    while True:
        result = subprocess.run([
            "sudo", "podman", "exec", "-it", RADIO_CONTAINER, "/bin/bash", "-i"
        ])
        if result.returncode:
            print(f"O shell Kali Wi-Fi encerrou com codigo {result.returncode}.")
        if input("Shell encerrado. Enter volta ao Debian; R reabre o Kali Wi-Fi: ").strip().lower() != "r":
            return
        with lock_path.open("w", encoding="utf-8") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            _prepare_radio_container()


def _prepare_container(runtime: str) -> None:
    if not _container_exists(runtime):
        if not _image_exists(runtime):
            answer = input(f"Baixar a imagem oficial {IMAGE}? [s/N] ").strip().lower()
            if answer not in ("s", "sim"):
                raise KaliError("Imagem nao baixada. Execute o perfil novamente quando quiser.")
            print("Baixando imagem Kali. Isso requer conexao e espaco em disco...")
            _run([runtime, "pull", IMAGE])
        print("Criando o contêiner persistente fjr-kali...")
        # Host networking makes the physical Wi-Fi interface visible to `iw`.
        # The container remains rootless and receives no host filesystem mounts.
        _run([runtime, "run", "-d", "--name", CONTAINER, "--hostname", "fjr-kali",
              "--add-host", "fjr-kali:127.0.1.1",
              "--network", "host", "--security-opt=no-new-privileges", IMAGE, "sleep", "infinity"])
    elif not _container_running(runtime):
        _run([runtime, "start", CONTAINER])
    _enable_host_network(runtime)
    _install_starter_tools(runtime)


def _prepare_locked() -> str:
    lock_path = config.data_dir() / "kali" / "setup.lock"
    lock_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with lock_path.open("w", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        runtime = _runtime()
        _prepare_container(runtime)
        return runtime


def open_shell() -> None:
    """Enter the same persistent Kali container from each of the two tmux panes."""
    config.ensure_user_dirs()
    while True:
        runtime = _prepare_locked()
        # Debian/Kali installs administrative tools such as `iw` in /usr/sbin.
        # Set PATH explicitly so interactive shells can find them regardless of
        # the environment inherited from tmux or the container image defaults.
        result = subprocess.run([
            runtime, "exec", "--privileged", "-it", CONTAINER,
            "env", f"PATH={KALI_PATH}", "/bin/bash", "-i",
        ])
        if result.returncode:
            print(f"O shell Kali encerrou com codigo {result.returncode}.")
        answer = input("Shell Kali encerrado. Enter volta ao terminal Debian; R reabre o Kali: ").strip().lower()
        if answer != "r":
            return

