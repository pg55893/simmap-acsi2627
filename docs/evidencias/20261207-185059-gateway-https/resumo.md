# Ponto de entrada HTTPS (gateway Caddy)

Verificado com `./scripts/testar_gateway.sh` em 2026-12-07 18:50 (UTC), contra https://localhost.

| Verificação | Esperado | Obtido | |
|---|---|---|---|
| HTTP redireciona para HTTPS | 308 https://localhost/consola | 308 https://localhost/consola | ok |
| Certificado válido (cadeia da CA local) | 0 | 0 | ok |
| Protocolo | TLSv1.3 | TLSv1.3 | ok |
| Frontend: mapa | 200 text/html | 200 text/html | ok |
| Frontend: consola (rota da app) | 200 text/html | 200 text/html | ok |
| Feed GTFS-RT (aberto) | 200 application/x-protobuf | 200 application/x-protobuf | ok |
| API REST sem chave | 401 | 401 | ok |
| API REST com chave | 200 | 200 | ok |
| Gestão com chave de consumidor | 403 | 403 | ok |
| Gestão com chave de administrador | 200 | 200 | ok |
| Cabeçalho Server escondido |  |  | ok |

Resultado: todas as verificações passaram.

Certificado: /CN=Caddy Local Authority - 2026 ECC Root (autoridade local do Caddy, `tls internal`).
