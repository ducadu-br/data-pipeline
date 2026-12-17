# Ingest de tempos (Motolink / Saipos → `app.central_tempo`)

- Uma linha por pedido (`id_sale`), competência pelo dia do início do preparo.
- Campos: `cozinha_min`, `espera_min`, `rota_min`, `ciclo_min`, `raio_km`, `no_prazo`.
- Carga via `PUT /operacional/cadastros/central-tempos` (módulo cadastros/admin) em lote JSON, ou job futuro no data-pipeline espelhando `Tempos.xlsx` / Motolink.
- O P90 do Gabriel é calculado na Lambda a partir dos pedidos filtrados no período — não há grade estática no cadastro.