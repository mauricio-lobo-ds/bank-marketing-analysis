---
name: ds-eda
description: Inicia uma sessão de Análise Exploratória de Dados. Coleta contexto do usuário e delega para o ds-eda-agent.
argument-hint: "[caminho do dataset] [target opcional]"
---

Vou iniciar uma Análise Exploratória de Dados.

## Coleta de contexto

Antes de acionar o agente, preciso das seguintes informações. Se já foram fornecidas em `$ARGUMENTS`, extraia dali; caso contrário, pergunte ao usuário:

1. **Caminho do dataset** — caminho completo ou relativo ao arquivo (CSV, Excel, Parquet, etc.)
2. **Variável target** — existe uma variável alvo para predição? Qual é o nome da coluna? (pode ser "não sei ainda" ou "não se aplica")
3. **Tipo de análise**:
   - `simples` — análise de um único dataset
   - `comparativa` — comparar dois grupos (ex: train vs test, antes/depois, segmento A vs B)
   - Se comparativa: qual é o segundo dataset ou como separar os grupos?
4. **Objetivo da análise** — contexto do negócio ou pergunta que se quer responder (opcional, mas melhora muito as recomendações)

## Acionamento do agente

Com as informações coletadas, acione o **ds-eda-agent** passando:
- Caminho(s) do(s) dataset(s)
- Variável target (se informada)
- Tipo de análise (simples ou comparativa)
- Objetivo de negócio (se informado)

## Após a análise

Quando o ds-eda-agent retornar, apresente ao usuário:
1. Os relatórios HTML gerados e onde foram salvos
2. O resumo dos principais achados (qualidade, riscos, recomendações)
3. Sugestão do próximo passo conforme o fluxo natural:
   - Se houver problemas de qualidade (missing, outliers, tipos): **`/ds-wrangle`** para limpeza e transformação
   - Se os dados já estiverem limpos: **`/ds-ml-pipeline`** para modelagem
   - Para visualizações exploratórias adicionais: **`/ds-plot`**
