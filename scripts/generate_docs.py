#!/usr/bin/env python3
"""Genera docs/commands.md desde los docstrings de Typer.

Usa typer.main.get_command() para obtener el árbol Click subyacente,
que tiene los docstrings correctamente extraídos.
"""

from pathlib import Path

import click
import typer

from cli.main import app

DOCS_DIR = Path(__file__).resolve().parent.parent / "docs"
DOCS_DIR.mkdir(exist_ok=True)


def _render_option(opt: click.Option) -> str:
    name = "/".join(opt.opts) if opt.opts else opt.name
    help_text = opt.help or ""
    default = opt.default
    required = opt.required
    parts = []
    if required:
        parts.append("(requerido)")
    elif default is not None and not isinstance(default, (bool, type(None))):
        parts.append(f"[default: {default}]")
    help_suffix = f" — {help_text}" if help_text else ""
    return " ".join([f"- `{name}`{help_suffix}", *parts])


def _render_argument(arg: click.Argument) -> str:
    name = arg.name
    help_text = arg.help or ""
    help_suffix = f" — {help_text}" if help_text else ""
    return f"- `{name}`{help_suffix}"


def _render_command(full_name: str, cmd: click.Command) -> str:
    out = []
    out.append(f"## `oc {full_name}`\n")
    out.append(f"{cmd.help or 'Sin descripción.'}\n")

    # Argumentos posicionales
    args = [p for p in cmd.params if _es_argumento(p)]
    if args:
        out.append("\n**Argumentos:**\n")
        for a in args:
            out.append(_render_argument(a))

    # Opciones
    opts = [p for p in cmd.params if _es_opcion(p)]
    # Filtrar opciones internas de Typer (--help, --install-completion, etc.)
    opts = [o for o in opts if o.name not in ("help", "install_completion", "show_completion")]
    if opts:
        out.append("\n**Opciones:**\n")
        for o in opts:
            out.append(_render_option(o))

    out.append("")
    return "\n".join(out)


def _es_grupo(cmd: click.Command) -> bool:
    """Detecta grupos Click y TyperGroup (que no hereda de click.Group)."""
    return hasattr(cmd, "commands") and isinstance(cmd.commands, dict)


def _es_argumento(param) -> bool:
    return isinstance(param, click.Argument) or type(param).__name__.endswith("Argument")


def _es_opcion(param) -> bool:
    return isinstance(param, click.Option) or type(param).__name__.endswith("Option")


def _walk_group(prefix: str, group: click.Group, lines: list):
    """Recorre recursivamente un grupo Click."""
    for name in sorted(group.commands.keys()):
        cmd = group.commands[name]
        full = f"{prefix} {name}" if prefix else name
        if _es_grupo(cmd):
            lines.append(f"## `{full}`\n")
            lines.append(f"{cmd.help or 'Sin descripción.'}\n")
            lines.append(f"\nSubcomandos disponibles. Usa `oc {full} --help` para verlos.\n")
            _walk_group(full, cmd, lines)
        else:
            lines.append(_render_command(full, cmd))


def main():
    lines = [
        "# Comandos de OpenCurator\n",
        "Generado automáticamente desde los docstrings del código. "
        "Para cambios, edita `cli/main.py` y regenera con "
        "`python scripts/generate_docs.py`.\n",
    ]

    # Obtener el comando Click raíz
    root = typer.main.get_command(app)

    # Comandos de primer nivel (no grupos)
    for name in sorted(root.commands.keys()):
        cmd = root.commands[name]
        if _es_grupo(cmd):
            # Lo manejamos después en el bloque de grupos
            continue
        lines.append(_render_command(name, cmd))

    # Grupos con sus subcomandos
    lines.append("\n---\n")
    lines.append("# Subcomandos\n")
    for name in sorted(root.commands.keys()):
        cmd = root.commands[name]
        if _es_grupo(cmd):
            lines.append("")
            _walk_group(name, cmd, lines)

    out_path = DOCS_DIR / "commands.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"✓ {out_path} generado")


if __name__ == "__main__":
    main()
