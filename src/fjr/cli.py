"""FJR command line launcher and terminal menus."""
from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from . import __version__, config
from .layouts import SLUG, LayoutError, all_layouts, delete_custom, get_layout, save_custom
from .tmux_engine import TmuxError, open_layout


def _settings_path() -> Path:
    return config.config_dir() / "settings.json"


def _settings() -> dict:
    try:
        value = json.loads(_settings_path().read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_settings(data: dict) -> None:
    config.config_dir().mkdir(parents=True, exist_ok=True)
    _settings_path().write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _editor(path: Path) -> bool:
    editor = os.environ.get("EDITOR") or shutil.which("nano") or shutil.which("vi")
    if not editor:
        print("Editor nao encontrado. Defina EDITOR ou instale nano.")
        return False
    return subprocess.call([*shlex.split(editor), str(path)]) == 0


def _configure() -> None:
    config.ensure_user_dirs()
    path = config.env_file()
    example = Path(__file__).resolve().parents[2] / ".env.example"
    template = example.read_text(encoding="utf-8") if example.exists() else "# Configure as chaves de API do FJR\n"
    if not path.exists():
        path.write_text(template, encoding="utf-8")
    else:
        current = path.read_text(encoding="utf-8")
        existing_keys = {
            line.split("=", 1)[0].strip()
            for line in current.splitlines()
            if line.strip() and not line.lstrip().startswith("#") and "=" in line
        }
        missing = [
            line for line in template.splitlines()
            if line.strip() and not line.lstrip().startswith("#") and "=" in line
            and line.split("=", 1)[0].strip() not in existing_keys
        ]
        if missing:
            path.write_text(current.rstrip() + "\n\n# Novas configuracoes disponiveis\n" + "\n".join(missing) + "\n",
                            encoding="utf-8")
    path.chmod(0o600)
    _editor(path)


def _choose_ai(layout: dict) -> None:
    settings = _settings()
    default_mode = settings.get("ai_mode", "api")
    print("\nPane principal de assistencia")
    print("1) Chat IA por API (Groq, Grok, OpenAI, Claude ou endpoint compativel)")
    print("2) Codex CLI (login gerenciado pelo proprio Codex)")
    answer = input(f"Escolha [1/2, padrao {'2' if default_mode == 'codex' else '1'}]: ").strip()
    mode = "codex" if answer == "2" else "api" if answer == "1" else default_mode
    settings["ai_mode"] = mode
    _save_settings(settings)
    if mode == "codex":
        if not shutil.which("codex"):
            answer = input("Codex CLI nao encontrado. Deseja instalar agora? [s/N] ").strip().lower()
            if answer not in ("s", "sim"):
                print("Instale em outro momento pelo README; abrindo shell nesta pane.")
                return
            if not shutil.which("npm"):
                answer = input("Node.js/npm ausentes. Instalar via apt agora? [s/N] ").strip().lower()
                if answer not in ("s", "sim"):
                    print("Instale Node.js/npm e tente novamente.")
                    return
                if subprocess.run(["sudo", "apt-get", "update"]).returncode or subprocess.run(
                    ["sudo", "apt-get", "install", "-y", "nodejs", "npm"]
                ).returncode:
                    print("Falha ao instalar Node.js/npm; verifique a conexao e as permissoes sudo.")
                    return
            result = subprocess.run(["npm", "install", "--global", "@openai/codex"])
            if result.returncode and input("npm sem permissao global. Tentar com sudo? [s/N] ").strip().lower() in ("s", "sim"):
                result = subprocess.run(["sudo", "npm", "install", "--global", "@openai/codex"])
            if result.returncode:
                print("Instalacao falhou. Verifique permissao do npm e tente: sudo npm install -g @openai/codex")
                return
        workspace = config.data_dir() / "workspaces" / layout["id"]
        workspace.mkdir(parents=True, exist_ok=True)
        instructions = workspace / "AGENTS.md"
        if not instructions.exists():
            instructions.write_text(
                "# Contexto do laboratorio FJR: " + layout["name"] + "\n\n" +
                layout["description"] + "\n\n" + layout["system_prompt"] +
                "\n\nAtue somente em ativos explicitamente autorizados. Antes de operacoes que alterem sistemas,"
                " confirme escopo e impacto com o usuario.\n", encoding="utf-8")
        os.chdir(workspace)
        while True:
            subprocess.call(["codex"])
            answer = input("Codex encerrou. Enter volta ao shell; R inicia novamente: ").strip().lower()
            if answer != "r":
                return
    from .ai import run_chat
    run_chat(layout["id"])


def _launch(layout_id: str) -> None:
    layout = get_layout(layout_id)
    open_layout(layout)


def _layout_menu() -> None:
    while True:
        layouts = all_layouts()
        print("\n=== FJR | Escolha um laboratorio ===")
        for number, item in enumerate(layouts, 1):
            print(f"{number}) {item['name']} — {item['description']}")
        print("E) Editar/criar layout   X) Excluir layout personalizado   C) Configuracao   Q) Sair")
        choice = input("FJR> ").strip().lower()
        if choice in ("q", "sair", "0"):
            return
        if choice == "c":
            _configure()
            continue
        if choice == "e":
            _edit_layout(layouts)
            continue
        if choice == "x":
            _delete_layout(layouts)
            continue
        if choice.isdigit() and 1 <= int(choice) <= len(layouts):
            try:
                _launch(layouts[int(choice) - 1]["id"])
            except (LayoutError, TmuxError, OSError) as exc:
                print(f"Erro ao iniciar laboratorio: {exc}")
                input("Pressione Enter para continuar...")


def _edit_layout(layouts: list[dict]) -> None:
    print("\nDigite um numero para editar (uma copia personalizada sera criada), N para novo, Enter para cancelar.")
    for number, item in enumerate(layouts, 1):
        print(f"{number}) {item['name']} [{item['id']}]")
    choice = input("Editar> ").strip().lower()
    if not choice:
        return
    if choice == "n":
        layout_id = input("ID (ex.: meu-lab): ").strip()
        if not layout_id:
            return
        if not SLUG.fullmatch(layout_id):
            print("ID invalido. Use letras minusculas, numeros, _ ou - (ate 40 caracteres).")
            return
        data = {"id": layout_id, "name": "Novo laboratorio", "description": "Laboratorio personalizado",
                "system_prompt": "Voce e um assistente de laboratorio. Trabalhe apenas em sistemas autorizados.",
                "panes": [{"title": "Terminal 1", "command": ["bash"]}]}
        temporary = config.config_dir() / f"{layout_id}.json.tmp"
    elif choice.isdigit() and 1 <= int(choice) <= len(layouts):
        original = layouts[int(choice) - 1]
        data = {key: value for key, value in original.items() if not key.startswith("_")}
        temporary = config.config_dir() / f"{data['id']}.json.tmp"
    else:
        return
    config.config_dir().mkdir(parents=True, exist_ok=True)
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        if not _editor(temporary):
            print("Edicao cancelada.")
            return
        edited = json.loads(temporary.read_text(encoding="utf-8"))
        target = save_custom(edited)
        print(f"Layout salvo: {target}")
    except (OSError, json.JSONDecodeError, LayoutError) as exc:
        print(f"Layout nao salvo: {exc}")
    finally:
        temporary.unlink(missing_ok=True)


def _delete_layout(layouts: list[dict]) -> None:
    custom = [item for item in layouts if item["_path"].parent == config.config_dir() / "layouts"]
    if not custom:
        print("Nao ha layouts personalizados para excluir.")
        return
    for number, item in enumerate(custom, 1):
        print(f"{number}) {item['name']} [{item['id']}]")
    choice = input("Numero (Enter cancela): ").strip()
    if not choice:
        return
    if choice.isdigit() and 1 <= int(choice) <= len(custom):
        item = custom[int(choice) - 1]
        if input(f"Excluir {item['name']}? Digite EXCLUIR para confirmar: ") == "EXCLUIR":
            delete_custom(item["id"])
            print("Layout excluido.")


def main() -> None:
    args = sys.argv[1:]
    try:
        if args and args[0] == "ai":
            import argparse
            parser = argparse.ArgumentParser(prog="fjr ai")
            parser.add_argument("--layout", required=True)
            _choose_ai(get_layout(parser.parse_args(args[1:]).layout))
            shell = os.environ.get("SHELL", "bash")
            os.execvp(shell, [shell])
            return
        if args and args[0] == "pane":
            import argparse
            parser = argparse.ArgumentParser()
            parser.add_argument("--layout", required=True)
            parser.add_argument("--title", required=True)
            pane_args = parser.parse_args(args[1:])
            print(f"FJR | {pane_args.title} | perfil {pane_args.layout}")
            os.execvp(os.environ.get("SHELL", "bash"), [os.environ.get("SHELL", "bash")])
        if args and args[0] == "--version":
            print(f"FJR Lab {__version__}")
            return
        if args and args[0] == "--layout":
            _choose_ai(get_layout(args[1]))
            return
        config.ensure_user_dirs()
        if not shutil.which("tmux"):
            print("tmux e necessario. Instale com: sudo apt install tmux")
        _layout_menu()
    except (LayoutError, OSError, ValueError) as exc:
        print(f"FJR: {exc}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
