#!/usr/bin/env python3
"""Calcula la siguiente versión SemVer de un componente a partir de sus etiquetas (<comp>-vX.Y.Z)
y de los mensajes de commit convencionales que tocan su carpeta desde la última etiqueta.
  feat!: o BREAKING CHANGE -> mayor | feat: -> menor | resto (fix, chore, build...) -> parche
Uso: python3 tools/ci/version.py <componente>   (imprime la versión, p. ej. 1.3.0)"""
import os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__))
from componentes import COMPONENTES


def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True).stdout.strip()


def main():
    comp = sys.argv[1]
    etiquetas = [t for t in git("tag", "--list", f"{comp}-v*", "--sort=-v:refname").splitlines() if t]
    if not etiquetas:
        print("1.0.0"); return
    ultima = etiquetas[0]
    mayor, menor, parche = map(int, re.findall(r"\d+", ultima.split("-v")[1])[:3])
    mensajes = git("log", f"{ultima}..HEAD", "--format=%s%n%b%n--fin--", "--", COMPONENTES[comp], "shared/")
    if not mensajes:
        print(f"{mayor}.{menor}.{parche}"); return
    if re.search(r"^\w+(\(.+\))?!:|BREAKING CHANGE", mensajes, re.M):
        print(f"{mayor + 1}.0.0")
    elif re.search(r"^feat(\(.+\))?:", mensajes, re.M):
        print(f"{mayor}.{menor + 1}.0")
    else:
        print(f"{mayor}.{menor}.{parche + 1}")


if __name__ == "__main__":
    main()
