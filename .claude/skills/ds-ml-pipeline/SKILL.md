---
name: ds-ml-pipeline
description: Inicia um pipeline de Machine Learning com scikit-learn. Coleta contexto do problema e delega para o ds-sklearn-agent.
argument-hint: "[caminho do dataset] [coluna target]"
---

Vou iniciar um pipeline de Machine Learning com scikit-learn.

## Coleta de contexto

Se as informações não estiverem em `$ARGUMENTS`, pergunte ao usuário:

1. **Caminho do dataset** — arquivo já limpo e pronto para modelagem (se não, rode `/ds-eda` primeiro)
2. **Coluna target** — qual variável deseja prever?
3. **Tipo de tarefa**:
   - Classificação (binária ou multiclasse)?
   - Regressão (valor numérico contínuo)?
   - Clustering (sem target definido)?
4. **Métrica de sucesso** — o que é "bom" para o negócio? (ex: minimizar falsos negativos, maximizar precisão, etc.)
5. **Colunas a ignorar** — IDs, datas brutas, colunas com leakage conhecido?
6. **Restrições** — modelo precisa ser interpretável? Há limite de tempo de inferência?

## Acionamento do agente

Com as informações coletadas, acione o **ds-sklearn-agent** passando todo o contexto acima.

## Após o pipeline

Quando o ds-sklearn-agent retornar, apresente ao usuário:
1. Métricas do modelo final vs. baseline
2. Top features mais importantes
3. Artefatos salvos (modelo `.joblib`, gráficos de avaliação)
4. Sugestão de próximo passo: visualizações adicionais (`/ds-plot`) ou ajustes no pré-processamento (`/ds-wrangle`)
