---
name: ds-wrangle
description: Inicia limpeza e transformação de dados. Coleta contexto e delega para o ds-wrangler-agent.
argument-hint: "[caminho do dataset] [caminho do relatório EDA opcional]"
---

Vou iniciar a limpeza e transformação do dataset.

## Coleta de contexto

Se as informações não estiverem em `$ARGUMENTS`, pergunte ao usuário:

1. **Caminho do dataset** — arquivo a ser limpo (preferencialmente `data/raw/` ou `data/interim/`)
2. **Relatório ou resumo da EDA** — se `/ds-eda` já foi executado, informe onde está o resumo de achados. O wrangler usa esses achados como ponto de partida para as decisões de limpeza. Se a EDA não foi feita, recomende fazê-la primeiro com `/ds-eda`.
3. **Decisões já tomadas** — o usuário já decidiu algo sobre missing, outliers ou colunas a remover? Informe para o agente não perguntar novamente.
4. **Dataset de destino** — onde salvar o arquivo limpo? (padrão: `data/processed/`)

## Acionamento do agente

Com as informações coletadas, acione o **ds-wrangler-agent** passando:
- Caminho do dataset
- Achados relevantes da EDA (se disponíveis): colunas com missing e percentual, outliers identificados, colunas suspeitas de leakage ou baixa variância
- Decisões já tomadas pelo usuário
- Caminho de destino do arquivo limpo

## Após o wrangling

Quando o ds-wrangler-agent retornar, apresente ao usuário:
1. Relatório de transformações aplicadas e shape final
2. Arquivo limpo gerado e caminho
3. Pontos que ficaram em aberto e precisam de decisão
4. Sugestão do próximo passo: modelagem (`/ds-ml-pipeline`) ou visualizações (`/ds-plot`)
