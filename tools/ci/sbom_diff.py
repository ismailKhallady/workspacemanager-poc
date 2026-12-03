#!/usr/bin/env python3
"""Compara dos SBOM CycloneDX (rama base y cambio) y lista qué componentes se añaden,
se quitan o cambian de versión. Es la forma de "detectar cambios" en la cadena de suministro.
Uso: python3 tools/ci/sbom_diff.py base.cdx.json head.cdx.json [--salida diff.json]"""
import json, os, sys


def componentes(ruta):
    d = json.load(open(ruta))
    res = {}
    for c in d.get("components", []):
        tipo = (c.get("purl") or "").split("/")[0].replace("pkg:", "") or c.get("type", "?")
        res.setdefault((tipo, c["name"]), set()).add(c.get("version", ""))
    return res


def main():
    base, head = componentes(sys.argv[1]), componentes(sys.argv[2])
    añadidos = sorted(k for k in head if k not in base)
    quitados = sorted(k for k in base if k not in head)
    cambiados = sorted(k for k in head if k in base and head[k] != base[k])
    md = ["### Cambios en el SBOM", "",
          f"Componentes únicos: {len(base)} en la base, {len(head)} en el cambio. "
          f"**{len(añadidos)} añadidos, {len(quitados)} quitados, {len(cambiados)} con otra versión.**", ""]
    if añadidos or quitados or cambiados:
        md += ["| Cambio | Ecosistema | Componente | Versión |", "|---|---|---|---|"]
        md += [f"| añadido | {t} | {n} | {', '.join(sorted(head[(t, n)]))} |" for t, n in añadidos]
        md += [f"| quitado | {t} | {n} | {', '.join(sorted(base[(t, n)]))} |" for t, n in quitados]
        md += [f"| versión | {t} | {n} | {', '.join(sorted(base[(t, n)]))} → {', '.join(sorted(head[(t, n)]))} |"
               for t, n in cambiados]
    texto = "\n".join(md) + "\n"
    print(texto)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(texto)
    if "--salida" in sys.argv:
        json.dump({"añadidos": añadidos, "quitados": quitados, "cambiados": cambiados},
                  open(sys.argv[sys.argv.index("--salida") + 1], "w"), indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
