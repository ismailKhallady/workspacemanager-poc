#!/usr/bin/env python3
"""Vulnerabilidades conocidas de las dependencias NuGet (base de avisos de GitHub vía nuget.org).
  extraer:  python3 tools/ci/vulnerabilidades.py extraer <ruta.sln> <salida.json>
  comparar: python3 tools/ci/vulnerabilidades.py comparar <base.json> <head.json>
Al comparar solo se bloquea si el cambio INTRODUCE vulnerabilidades High o Critical:
las heredadas se informan pero no frenan la integración."""
import json, os, re, subprocess, sys

PROY = re.compile(r"Project [`'](?P<p>[^`']+)[`'] has the following vulnerable packages")
FILA = re.compile(r"^\s*>\s*(?P<pkg>\S+)\s+(?:\S+\s+)?(?P<ver>\d[\w.\-]*)\s+(?P<sev>Low|Moderate|High|Critical)\s+(?P<url>\S+)")
SIGUE = re.compile(r"^\s+(?P<sev>Low|Moderate|High|Critical)\s+(?P<url>https\S+)")


def extraer(sln, salida):
    out = subprocess.run(["dotnet", "list", os.path.abspath(sln), "package", "--vulnerable", "--include-transitive"],
                         capture_output=True, text=True, env={**os.environ, "DOTNET_CLI_UI_LANGUAGE": "en"}).stdout
    hallazgos, proyecto, ultimo = set(), None, None
    for linea in out.splitlines():
        if m := PROY.search(linea):
            proyecto = m["p"]
        elif m := FILA.match(linea):
            ultimo = (m["pkg"], m["ver"])
            hallazgos.add((proyecto, *ultimo, m["sev"], m["url"]))
        elif (m := SIGUE.match(linea)) and ultimo:
            hallazgos.add((proyecto, *ultimo, m["sev"], m["url"]))
    datos = [dict(zip(("proyecto", "paquete", "version", "severidad", "aviso"), h)) for h in sorted(hallazgos)]
    json.dump(datos, open(salida, "w"), indent=2)
    print(f"{len(datos)} hallazgos guardados en {salida}")


def clave(h):
    return (h["paquete"], h["version"], h["aviso"])


def comparar(base, head):
    b = {clave(h) for h in json.load(open(base))}
    nuevos = [h for h in json.load(open(head)) if clave(h) not in b]
    unicos = list({clave(h): h for h in nuevos}.values())
    graves = [h for h in unicos if h["severidad"] in ("High", "Critical")]
    md = ["### Vulnerabilidades en dependencias", "",
          f"Heredadas de la rama base: {len(b)}. Nuevas en este cambio: **{len(unicos)}** ({len(graves)} High/Critical).", ""]
    if unicos:
        md += ["| Paquete | Versión | Severidad | Aviso |", "|---|---|---|---|"]
        md += [f"| {h['paquete']} | {h['version']} | {h['severidad']} | {h['aviso']} |" for h in unicos]
    texto = "\n".join(md) + "\n"
    print(texto)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(texto)
    if graves:
        sys.exit("El cambio introduce dependencias con vulnerabilidades High/Critical")


if __name__ == "__main__":
    {"extraer": extraer, "comparar": comparar}[sys.argv[1]](*sys.argv[2:])
