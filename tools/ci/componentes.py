"""Mapa de componentes del repositorio: qué carpeta pertenece a cada entregable.
Lo usan churn.py y version.py para hablar el mismo idioma que los filtros de cambios."""
COMPONENTES = {
    "booking": "services/booking/",
    "spaces": "services/spaces/",
    "identity": "services/identity/",
    "audit": "services/audit/",
    "gateway": "services/gateway/",
    "shared": "shared/",
    "web": "frontend/web/",
    "mobile": "frontend/mobile/",
    "db": "db/",
    "pipeline": ".github/",
    "tools": "tools/",
    "docs": "docs/",
}

SERVICIOS_DOTNET = ["booking", "spaces", "identity", "audit", "gateway"]


def componente_de(ruta: str) -> str:
    for nombre, prefijo in COMPONENTES.items():
        if ruta.startswith(prefijo):
            return nombre
    return "raiz"
