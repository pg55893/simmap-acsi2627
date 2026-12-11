"""Verificação automática de acessibilidade WCAG 2.1 A e AA (RNF08) com o axe-core, num browser real.

Corre o axe-core no ecrã de entrada da consola, na consola com sessão iniciada, no editor de cenários e no mapa,
e grava as violações, as regras cumpridas e as que o axe não consegue decidir sozinho (a rever à mão).

Preparar (uma vez):
  pip install playwright && python -m playwright install chromium
  npm install --prefix tests/acessibilidade axe-core@4
Correr, com o sistema em execução (docker compose up -d):
  python tests/acessibilidade/verificar_wcag.py --url http://localhost:8080 --guardar
"""
from __future__ import annotations

import argparse
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from playwright.async_api import async_playwright

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
REGRAS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]


async def verificar(pagina, axe: str) -> dict:
    await pagina.add_script_tag(content=axe)
    return await pagina.evaluate("async (regras) => await axe.run(document, {runOnly: {type: 'tag', values: regras}})",
                                 REGRAS)


async def principal(url: str, chave: str, axe: str) -> dict[str, dict]:
    resultados = {}
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        pagina = await browser.new_page(viewport={"width": 1366, "height": 900})
        await pagina.goto(f"{url}/consola", wait_until="networkidle")
        resultados["consola (entrada)"] = await verificar(pagina, axe)
        await pagina.fill("#chave", chave)
        await pagina.click("button[type=submit]")
        await pagina.wait_for_selector(".cenarios li")
        await pagina.wait_for_timeout(1000)
        resultados["consola"] = await verificar(pagina, axe)
        await pagina.click("button.novo")
        resultados["consola (editor de cenário)"] = await verificar(pagina, axe)
        await pagina.goto(f"{url}/#15/41.4425/-8.2918", wait_until="networkidle")
        await pagina.wait_for_timeout(1500)
        resultados["mapa"] = await verificar(pagina, axe)
        await browser.close()
    return resultados


def resumo(resultados: dict[str, dict], inicio: datetime) -> str:
    linhas = ["# Verificação de acessibilidade WCAG 2.1 AA (RNF08)", "",
              f"axe-core {next(iter(resultados.values()))['testEngine']['version']}, regras {', '.join(REGRAS)}; "
              f"{inicio:%Y-%m-%d %H:%M} (UTC).", "",
              "| Ecrã | Violações | Regras cumpridas | A rever à mão |", "|---|---|---|---|"]
    for nome, r in resultados.items():
        rever = ", ".join(x["id"] for x in r["incomplete"]) or "—"
        linhas.append(f"| {nome} | {len(r['violations'])} | {len(r['passes'])} | {rever} |")
    for nome, r in resultados.items():
        for v in r["violations"]:
            linhas.append(f"- **{nome}**: `{v['id']}` ({v['impact']}, {len(v['nodes'])} elementos): {v['help']}")
    total = sum(len(r["violations"]) for r in resultados.values())
    linhas += ["", f"**Violações automáticas: {total}.** As regras \"a rever\" são as que o axe não decide sozinho "
               "(p. ex. contraste de texto sobre o mapa); verificam-se à mão.", ""]
    return "\n".join(linhas)


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--url", default="http://localhost:8080")
    a.add_argument("--chave", default="dev-admin-simmap")
    a.add_argument("--axe", default=str(AQUI / "node_modules" / "axe-core" / "axe.min.js"))
    a.add_argument("--guardar", action="store_true")
    args = a.parse_args()
    inicio = datetime.now(timezone.utc)
    resultados = asyncio.run(principal(args.url.rstrip("/"), args.chave, Path(args.axe).read_text(encoding="utf-8")))
    texto = resumo(resultados, inicio)
    print(texto)
    if args.guardar:
        pasta = RAIZ / "docs" / "evidencias" / f"{inicio:%Y%m%d-%H%M}-acessibilidade"
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / "resumo.md").write_text(texto, encoding="utf-8")
        compacto = {n: {"violations": r["violations"], "passes": [x["id"] for x in r["passes"]],
                        "incomplete": [x["id"] for x in r["incomplete"]]} for n, r in resultados.items()}
        (pasta / "resultados.json").write_text(json.dumps(compacto, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Gravado em {pasta.relative_to(RAIZ)}/")
    return 0 if all(not r["violations"] for r in resultados.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
