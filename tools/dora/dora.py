#!/usr/bin/env python3
"""Recopila las cuatro métricas DORA de un repositorio de GitHub usando solo su API REST.

  Frecuencia de despliegue: despliegues con estado "success" en el entorno production, por semana.
  Lead time for changes:    desde el primer commit incluido en un despliegue hasta que ese
                            despliegue queda en "success" en production.
  Change failure rate:      despliegues que fallan (estado failure/error) o que provocan una
                            incidencia (issue con etiqueta "incidente" que cita su SHA), entre
                            el total de despliegues.
  MTTR:                     desde que se abre la incidencia (alerta) hasta que se cierra, que
                            ocurre cuando un despliegue posterior restaura el servicio.

Solo usa la biblioteca estándar de Python, así que funciona tal cual en el contenedor de clase.
Uso:  python3 dora.py --repo propietario/repo [--dias 90] [--json dora.json] [--md dora.md]
Si existe la variable GITHUB_TOKEN se usa (en el pipeline); si no, se consulta de forma anónima
(vale para repositorios públicos, con un límite de 60 peticiones por hora)."""
import argparse, collections, datetime as dt, json, os, statistics, urllib.request

API = "https://api.github.com"


def get(ruta):
    req = urllib.request.Request(API + ruta, headers={"Accept": "application/vnd.github+json",
                                                      "User-Agent": "dora-gpi2"})
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", f"Bearer {os.environ['GITHUB_TOKEN']}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fecha(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def horas(delta):
    return round(delta.total_seconds() / 3600, 2)


def mediana(xs):
    return round(statistics.median(xs), 2) if xs else None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--repo", required=True)
    p.add_argument("--dias", type=int, default=90)
    p.add_argument("--entorno", default="production")
    p.add_argument("--json")
    p.add_argument("--md")
    a = p.parse_args()
    desde = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=a.dias)
    repo = a.repo

    # 1. Despliegues en producción y su estado final
    despliegues = []
    for d in get(f"/repos/{repo}/deployments?environment={a.entorno}&per_page=100"):
        if fecha(d["created_at"]) < desde:
            continue
        estados = get(f"/repos/{repo}/deployments/{d['id']}/statuses?per_page=100")
        finales = [e for e in estados if e["state"] in ("success", "failure", "error")]
        if not finales:
            continue  # en curso o sin resultado
        final = finales[0]  # la API devuelve el más reciente primero
        payload = d.get("payload") if isinstance(d.get("payload"), dict) else {}
        despliegues.append({"id": d["id"], "sha": d["sha"], "servicio": payload.get("servicio") or d.get("task", "deploy"),
                            "version": payload.get("version"), "creado": d["created_at"],
                            "estado": final["state"], "fin": final["created_at"]})
    despliegues.sort(key=lambda d: d["fin"])

    # 2. Incidencias del servicio de ticketing (GitHub Issues con etiqueta "incidente")
    incidencias = [i for i in get(f"/repos/{repo}/issues?labels=incidente&state=all&per_page=100")
                   if "pull_request" not in i and fecha(i["created_at"]) >= desde]
    shas_con_incidente = {d["sha"] for d in despliegues for i in incidencias if d["sha"][:7] in (i.get("body") or "")}

    # 3. Frecuencia de despliegue
    exitos = [d for d in despliegues if d["estado"] == "success"]
    por_semana = collections.Counter(fecha(d["fin"]).strftime("%G-W%V") for d in exitos)
    por_dia = collections.Counter(fecha(d["fin"]).date().isoformat() for d in exitos)

    # 4. Lead time for changes: primer commit nuevo de cada despliegue con éxito
    lead = []
    anterior = {}  # último SHA desplegado con éxito por servicio
    for d in exitos:
        prev = anterior.get(d["servicio"])
        if prev and prev != d["sha"]:
            commits = get(f"/repos/{repo}/compare/{prev}...{d['sha']}")["commits"]
        else:  # primer despliegue del servicio: commits del PR que lo provocó
            prs = get(f"/repos/{repo}/commits/{d['sha']}/pulls")
            commits = get(f"/repos/{repo}/pulls/{prs[0]['number']}/commits?per_page=100") if prs else []
        anterior[d["servicio"]] = d["sha"]
        if commits:
            primero = min(fecha(c["commit"]["author"]["date"]) for c in commits)
            lead.append({"despliegue": d["id"], "servicio": d["servicio"], "sha": d["sha"][:7],
                         "primer_commit": primero.isoformat(), "en_produccion": d["fin"],
                         "horas": horas(fecha(d["fin"]) - primero)})

    # 5. Change failure rate
    fallidos = [d for d in despliegues if d["estado"] != "success" or d["sha"] in shas_con_incidente]
    cfr = round(100 * len(fallidos) / len(despliegues), 1) if despliegues else None

    # 6. MTTR
    cerradas = [i for i in incidencias if i["state"] == "closed"]
    mttr = [{"issue": i["number"], "titulo": i["title"], "abierta": i["created_at"], "cerrada": i["closed_at"],
             "horas": horas(fecha(i["closed_at"]) - fecha(i["created_at"]))} for i in cerradas]

    semanas = max(1, a.dias / 7)
    r = {
        "repo": repo, "entorno": a.entorno, "ventana_dias": a.dias,
        "generado": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "despliegues_totales": len(despliegues), "despliegues_ok": len(exitos),
        "frecuencia": {"por_semana": dict(sorted(por_semana.items())), "por_dia": dict(sorted(por_dia.items())),
                       "media_semanal_ventana": round(len(exitos) / semanas, 2)},
        "lead_time_horas": {"mediana": mediana([x["horas"] for x in lead]), "detalle": lead},
        "change_failure_rate_pct": cfr,
        "despliegues_fallidos": [{"id": d["id"], "servicio": d["servicio"], "sha": d["sha"][:7], "estado": d["estado"]}
                                 for d in fallidos],
        "mttr_horas": {"mediana": mediana([x["horas"] for x in mttr]), "detalle": mttr,
                       "abiertas": [i["number"] for i in incidencias if i["state"] == "open"]},
    }

    md = [f"## Métricas DORA de {repo} (últimos {a.dias} días, entorno {a.entorno})", "",
          "| Métrica | Valor |", "|---|---|",
          f"| Frecuencia de despliegue | {len(exitos)} despliegues correctos ({r['frecuencia']['media_semanal_ventana']} por semana de media) |",
          f"| Lead time for changes (mediana) | {r['lead_time_horas']['mediana']} h |",
          f"| Change failure rate | {cfr} % ({len(fallidos)} de {len(despliegues)}) |",
          f"| MTTR (mediana) | {r['mttr_horas']['mediana']} h ({len(mttr)} incidencias cerradas, {len(r['mttr_horas']['abiertas'])} abiertas) |",
          "", "### Despliegues", "", "| Fin | Servicio | Versión | SHA | Estado |", "|---|---|---|---|---|"]
    md += [f"| {d['fin']} | {d['servicio']} | {d['version']} | {d['sha'][:7]} | {d['estado']} |" for d in despliegues]
    md += ["", "### Lead time por despliegue", "", "| Servicio | SHA | Primer commit | En producción | Horas |", "|---|---|---|---|---:|"]
    md += [f"| {x['servicio']} | {x['sha']} | {x['primer_commit']} | {x['en_produccion']} | {x['horas']} |" for x in lead]
    md += ["", "### Incidencias (MTTR)", "", "| Issue | Título | Abierta | Cerrada | Horas |", "|---|---|---|---|---:|"]
    md += [f"| #{x['issue']} | {x['titulo']} | {x['abierta']} | {x['cerrada']} | {x['horas']} |" for x in mttr]
    texto = "\n".join(md) + "\n"
    print(texto)
    if a.md:
        open(a.md, "a", encoding="utf-8").write(texto)
    if a.json:
        json.dump(r, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
