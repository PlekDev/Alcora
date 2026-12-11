import time
from typing import Any

from fastapi.testclient import TestClient


def _wait(client: TestClient, case_id: str) -> dict[str, Any]:
    for _ in range(200):
        data: dict[str, Any] = client.get(f"/casos/{case_id}").json()
        if data["estado"] != "procesando":
            return data
        time.sleep(0.02)
    raise AssertionError("El caso no terminó")


def test_flujo_completo(client: TestClient) -> None:
    case_id = client.post("/casos").json()["case_id"]

    r = client.post(
        f"/casos/{case_id}/archivos",
        files={"archivo": ("contrato.pdf", b"%PDF-1.4 ficticio", "application/pdf")},
    )
    assert r.status_code == 201

    texto = "El arrendador no me devuelve el depósito de 12000 en Guadalajara"
    r = client.post(f"/casos/{case_id}/mensajes", json={"texto": texto})
    assert r.status_code == 202
    data = _wait(client, case_id)
    assert data["estado"] == "esperando_aprobacion"
    assert data["datos"]["case_type"] == "renta"
    assert len(data["datos"]["files"]) == 1

    r = client.post(f"/casos/{case_id}/aprobacion", json={"aprobado": True})
    assert r.status_code == 202
    data = _wait(client, case_id)
    assert data["estado"] == "terminado"
    assert data["datos"]["deliverables"]


def test_aprobacion_fuera_de_turno(client: TestClient) -> None:
    case_id = client.post("/casos").json()["case_id"]
    r = client.post(f"/casos/{case_id}/aprobacion", json={"aprobado": True})
    assert r.status_code == 409


def test_caso_inexistente(client: TestClient) -> None:
    assert client.get("/casos/nada").status_code == 404


def test_rechaza_archivo_grande(client: TestClient) -> None:
    case_id = client.post("/casos").json()["case_id"]
    grande = b"0" * (1024 * 1024 + 1)
    r = client.post(
        f"/casos/{case_id}/archivos", files={"archivo": ("a.pdf", grande, "application/pdf")}
    )
    assert r.status_code == 413


def test_rechaza_tipo_no_permitido(client: TestClient) -> None:
    case_id = client.post("/casos").json()["case_id"]
    r = client.post(
        f"/casos/{case_id}/archivos",
        files={"archivo": ("x.exe", b"MZ", "application/x-msdownload")},
    )
    assert r.status_code == 415


def test_eventos_sse(client: TestClient) -> None:
    case_id = client.post("/casos").json()["case_id"]
    client.post(f"/casos/{case_id}/mensajes", json={"texto": "Quiero el divorcio"})
    _wait(client, case_id)
    with client.stream("GET", f"/casos/{case_id}/eventos") as r:
        lines: list[str] = []
        for line in r.iter_lines():
            lines.append(line)
            if line.startswith("event: estado"):
                break
    body = "\n".join(lines)
    assert '"agente": "clasificador"' in body
    assert '"estado": "listo"' in body


def test_cerrar_caso_borra_archivos(client: TestClient, settings: Any) -> None:
    case_id = client.post("/casos").json()["case_id"]
    client.post(
        f"/casos/{case_id}/archivos",
        files={"archivo": ("c.pdf", b"%PDF", "application/pdf")},
    )
    assert (settings.uploads_dir / case_id).exists()
    assert client.delete(f"/casos/{case_id}").status_code == 204
    assert not (settings.uploads_dir / case_id).exists()
    assert client.get(f"/casos/{case_id}").status_code == 404
