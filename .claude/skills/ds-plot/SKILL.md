---
name: ds-plot
description: Cria visualizações de dados. Coleta contexto da pergunta e do dataset e delega para o ds-dataviz-agent.
argument-hint: "[o que visualizar] [caminho do dataset opcional]"
---

Vou criar visualizações de dados.

## Coleta de contexto

Se as informações não estiverem em `$ARGUMENTS`, pergunte ao usuário:

1. **O que quer visualizar?** — descreva a pergunta ou insight que o gráfico deve responder (ex: "distribuição de idades", "vendas por região ao longo do tempo", "correlação entre variáveis")
2. **Caminho do dataset** — arquivo com os dados (se ainda não estiver carregado no contexto)
3. **Colunas envolvidas** — quais variáveis entram no gráfico?
4. **Público e formato** — é para exploração rápida, relatório ou apresentação? Prefere estático (PNG) ou interativo (HTML)?
5. **Contexto adicional** — há alguma variável de agrupamento, filtro ou período específico?

## Acionamento do agente

Com as informações coletadas, acione o **ds-dataviz-agent** passando todo o contexto acima.

## Após a geração

Quando o ds-dataviz-agent retornar, apresente ao usuário:
1. Os arquivos gerados e onde foram salvos
2. O que cada gráfico responde e o que observar
3. Sugestão de próximos gráficos complementares, se aplicável
