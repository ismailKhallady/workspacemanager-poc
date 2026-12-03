#!/usr/bin/env python3
"""Calcula el code churn (líneas añadidas + borradas) de un rango de commits, agrupado por
componente y por fichero. Uso:
    python3 tools/ci/churn.py --rango BASE..HEAD --salida churn.json [--resumen resumen.md]
    python3 tools/ci/churn.py --dias 30 ...      (churn de los últimos N días en la rama actual)
"""
import argparse, collections, json, subprocess, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from componentes import componente_de


def git_numstat(args):
    out = subprocess.run(["git", "log", "--no-merges", "--numstat", "--format=@%H|%an|%aI", *args],
                         capture_output=True, text=True, check=True).stdout
    commit = None
    for linea in out.splitlines():
        if linea.startswith("@"):
            commit = linea[1:].split("|")
        elif linea.strip():
            a, b, ruta = linea.split("\t", 2)
            if "=>" in ruta:  # renombrados: nos quedamos con la ruta nueva
                ruta = ruta.replace("{", "").replace("}", "").split(" => ")[-1]
            if a == "-":  # binarios
                continue
            yield commit, ruta, int(a), int(b)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--rango")
    p.add_argument("--dias", type=int)
    p.add_argument("--salida", required=True)
    p.add_argument("--resumen")
    a = p.parse_args()
    args = [a.rango] if a.rango else [f"--since={a.dias} days ago"]

    por_comp = collections.defaultdict(lambda: {"añadidas": 0, "borradas": 0, "ficheros": set(), "commits": set()})
    por_fichero = collections.Counter()
    commits = set()
    for (sha, autor, fecha), ruta, add, rem in git_numstat(args):
        c = por_comp[componente_de(ruta)]
        c["añadidas"] += add; c["borradas"] += rem
        c["ficheros"].add(ruta); c["commits"].add(sha)
        por_fichero[ruta] += add + rem
        commits.add(sha)

    resultado = {
        "rango": a.rango or f"últimos {a.dias} días",
        "commits": len(commits),
        "total": sum(v["añadidas"] + v["borradas"] for v in por_comp.values()),
        "componentes": {k: {"añadidas": v["añadidas"], "borradas": v["borradas"],
                            "churn": v["añadidas"] + v["borradas"], "ficheros": len(v["ficheros"]),
                            "commits": len(v["commits"])} for k, v in sorted(por_comp.items())},
        "ficheros_mas_cambiados": por_fichero.most_common(10),
    }
    with open(a.salida, "w", encoding="utf-8") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2)

    md = [f"### Code churn ({resultado['rango']})", "",
          f"{resultado['commits']} commits, {resultado['total']} líneas tocadas.", "",
          "| Componente | Añadidas | Borradas | Churn | Ficheros |", "|---|---:|---:|---:|---:|"]
    for k, v in resultado["componentes"].items():
        md.append(f"| {k} | {v['añadidas']} | {v['borradas']} | {v['churn']} | {v['ficheros']} |")
    md += ["", "Ficheros con más churn:", ""] + [f"- `{r}`: {n}" for r, n in resultado["ficheros_mas_cambiados"]]
    texto = "\n".join(md) + "\n"
    print(texto)
    if a.resumen:
        with open(a.resumen, "a", encoding="utf-8") as f:
            f.write(texto)


if __name__ == "__main__":
    main()
