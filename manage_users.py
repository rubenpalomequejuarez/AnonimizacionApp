#!/usr/bin/env python3
"""Gestión de usuarios desde la línea de comandos.

Para el día a día existe el panel de Administración en la web; este script sigue
siendo necesario para crear el primer admin y como respaldo.
Siempre debe quedar al menos un administrador activo (también se aplica aquí).

Ejemplos:
  python manage_users.py add ana --role admin      # pide la contraseña sin mostrarla
  python manage_users.py add luis                  # rol 'user' por defecto
  python manage_users.py list
  python manage_users.py passwd luis
  python manage_users.py role luis --role admin
  python manage_users.py disable luis              # impide el acceso sin borrar sus datos
  python manage_users.py enable luis

La contraseña nunca se pasa como argumento (quedaría en el historial del shell):
se pide por teclado, o con --password-stdin se lee una línea de la entrada estándar.
No hace falta tener el servidor parado: los cambios se aplican en la siguiente petición
(cambiar la contraseña o desactivar a alguien cierra sus sesiones abiertas).
"""
import sys
import argparse
import getpass

from server import users
from server.config import ROLES, USERS_FILE, MIN_PASSWORD_LENGTH


def read_password(args, confirm=True):
    if args.password_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    pw = getpass.getpass(f"Contraseña (mín. {MIN_PASSWORD_LENGTH} caracteres): ")
    if confirm and getpass.getpass("Repite la contraseña: ") != pw:
        raise users.UserError("Las contraseñas no coinciden")
    return pw


def cmd_add(args):
    name = users.create_user(args.username, read_password(args), args.role)
    print(f"✅ Usuario '{name}' creado con rol '{args.role}'")


def cmd_list(args):
    rows = users.list_users()
    if not rows:
        print("No hay usuarios. Crea el primero con:  python manage_users.py add <usuario> --role admin")
        return
    print(f"{'USUARIO':<20}{'ROL':<8}{'ACTIVO':<8}CREADO")
    for u in rows:
        print(f"{u['username']:<20}{u['role']:<8}{'sí' if u['active'] else 'no':<8}{u['created'] or '-'}")


def cmd_passwd(args):
    users.set_password(args.username, read_password(args))
    print(f"✅ Contraseña de '{args.username}' actualizada (sus sesiones abiertas se cierran)")


def cmd_role(args):
    users.set_role(args.username, args.role)
    print(f"✅ '{args.username}' ahora tiene rol '{args.role}'")


def cmd_disable(args):
    users.set_active(args.username, False)
    print(f"✅ '{args.username}' desactivado")


def cmd_enable(args):
    users.set_active(args.username, True)
    print(f"✅ '{args.username}' activado")


def build_parser():
    parser = argparse.ArgumentParser(description="Gestión de usuarios", formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog=f"Archivo de usuarios: {USERS_FILE}")
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name, fn, help_, role=False, password=False):
        p = sub.add_parser(name, help=help_)
        if name != "list":
            p.add_argument("username")
        if role:
            p.add_argument("--role", choices=ROLES, required=(name == "role"), default="user")
        if password:
            p.add_argument("--password-stdin", action="store_true", help="leer la contraseña de la entrada estándar")
        p.set_defaults(func=fn)

    add("add",     cmd_add,     "crear un usuario", role=True, password=True)
    add("list",    cmd_list,    "listar usuarios")
    add("passwd",  cmd_passwd,  "cambiar la contraseña", password=True)
    add("role",    cmd_role,    "cambiar el rol", role=True)
    add("disable", cmd_disable, "desactivar un usuario")
    add("enable",  cmd_enable,  "reactivar un usuario")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except users.UserError as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
