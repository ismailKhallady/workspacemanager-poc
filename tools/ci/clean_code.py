#!/usr/bin/env python3
"""Revisión de clean code de un servicio .NET con los analizadores de Roslyn (reglas CA).
Compila con AnalysisLevel=8.0-recommended, cuenta los avisos únicos por regla y los compara
con la línea base de quality/clean-code-baseline.json (técnica de "trinquete": la deuda heredada
se tolera, pero un cambio no puede empeorarla).
Uso: python3 tools/ci/clean_code.py <servicio> [--actualizar-baseline]
"""
import collections, glob, json, os, re, subprocess, sys

BASELINE = "quality/clean-code-baseline.json"
AVISO = re.compile(r"^(?P<fich>[^(]+)\((?P<lin>\d+),\d+\): warning (?P<regla>[A-Z]+\d+):")


def analizar(servicio):
    csproj = glob.glob(f"services/{servicio}/src/*.csproj")[0]
    out = subprocess.run(["dotnet", "build", csproj, "--no-incremental", "-nologo", "-clp:NoSummary",
                          "-p:AnalysisLevel=8.0-recommended", "-p:TreatWarningsAsErrors=false"],
                         capture_output=True, text=True)
    if out.returncode != 0:
        print(out.stdout[-3000:]); sys.exit("La compilación ha fallado")
    unicos = set()
    for linea in out.stdout.splitlines():
        m = AVISO.match(linea.strip())
        if m and f"/services/{servicio}/" in m["fich"].replace("\\", "/"):
            unicos.add((os.path.relpath(m["fich"]), m["lin"], m["regla"]))
    return collections.Counter(r for _, _, r in unicos)


def main():
    servicio = sys.argv[1]
    reglas = analizar(servicio)
    total = sum(reglas.values())
    base = json.load(open(BASELINE)) if os.path.exists(BASELINE) else {}
    if "--actualizar-baseline" in sys.argv:
        os.makedirs(os.path.dirname(BASELINE), exist_ok=True)
        base[servicio] = total
        json.dump(base, open(BASELINE, "w"), indent=2, sort_keys=True)
        print(f"Línea base de {servicio}: {total}"); return
    limite = base.get(servicio, 0)
    md = [f"### Clean code: {servicio}", "", f"Avisos de analizadores: **{total}** (línea base {limite})", "",
          "| Regla | Avisos |", "|---|---:|"] + [f"| {r} | {n} |" for r, n in reglas.most_common(10)]
    texto = "\n".join(md) + "\n"
    print(texto)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(texto)
    json.dump({"servicio": servicio, "total": total, "baseline": limite, "reglas": reglas},
              open(f"clean-code-{servicio}.json", "w"), indent=2)
    if total > limite:
        sys.exit(f"Clean code: {servicio} pasa de {limite} a {total} avisos. Corrige los nuevos antes de integrar.")


if __name__ == "__main__":
    main()
