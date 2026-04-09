---
name: testing
description: >
  Geração obrigatória de testes após implementação de qualquer lógica relevante.
  Use esta skill ao criar novas funções, endpoints, pipelines ou módulos.
  Gera testes unitários, de integração e de borda, executa a suite e só conclui
  a tarefa se todos os testes passarem.
---

Gere e execute os testes para o código que acabou de ser implementado. Siga os blocos abaixo e não declare a tarefa concluída antes de todos os testes passarem.

## 1. Mapeie o que precisa ser testado

Antes de escrever qualquer teste, liste explicitamente:

- Quais funções ou métodos foram criados ou modificados?
- Há endpoints HTTP, jobs, pipelines ou scripts de entrada?
- Quais são as dependências externas (banco, API, filesystem, fila)?

Essa lista vira o escopo dos testes. Nada na lista pode ficar sem cobertura.

## 2. Testes unitários — funções e métodos

Para cada função nova ou modificada, escreva testes que cubram:

**Happy path**
- Entrada válida e representativa → saída esperada correta.

**Casos de borda**
- Input vazio (`""`, `[]`, `{}`)
- Input `None` / `null`
- Tipos errados (ex: string onde se espera int, lista onde se espera dict)
- Valores no limite (zero, negativo, string muito longa, número máximo)
- Coleções com um único elemento vs. coleções grandes

**Caminhos de erro**
- O que acontece quando uma dependência falha? (mocke a dependência e simule a falha)
- A função levanta a exceção correta com a mensagem correta?
- Há comportamento de fallback? Ele está testado?

Regra: se a função tem um `if`, ela precisa de pelo menos um teste para cada branch.

## 3. Testes de integração — endpoints e pipelines

Para cada endpoint HTTP ou pipeline de dados:

- Teste o fluxo completo de ponta a ponta com dados reais (ou fixtures representativas)
- Valide o status code, o schema da resposta e os efeitos colaterais (o que foi gravado no banco, o que foi emitido na fila)
- Teste autenticação/autorização: acesso negado retorna 401/403? Acesso permitido retorna o dado correto?
- Para pipelines: valide o shape e os tipos do output, não apenas que "não quebrou"

Não use mocks para o banco de dados em testes de integração — use uma instância de teste real ou um banco em memória. Mocks em integração mascaram divergências que aparecem em produção.

## 4. Nomenclatura e organização

Siga o padrão do projeto se já existir. Se não existir, use:

```
tests/
├── unit/
│   └── test_<módulo>.py
└── integration/
    └── test_<fluxo>.py
```

Nome dos testes: `test_<função>_<cenário>_<resultado_esperado>`
Exemplos:
- `test_calcular_desconto_cliente_vip_retorna_20_porcento`
- `test_criar_usuario_email_duplicado_levanta_value_error`
- `test_processar_pagamento_gateway_timeout_retorna_erro_503`

Nomes descritivos eliminam a necessidade de ler o corpo do teste para entender o que falhou.

## 5. Execute e valide

Após escrever os testes:

1. Execute a suite completa (`pytest`, `npm test`, `go test ./...` — conforme o projeto)
2. Reporte o resultado: quantos passaram, quantos falharam, qual foi a cobertura
3. Se algum teste falhou: corrija o código (não o teste, a menos que o teste esteja errado) e execute novamente
4. **Não declare a tarefa concluída enquanto houver testes falhando**

Se não for possível executar os testes no ambiente atual (ex: dependência de infraestrutura indisponível), declare isso explicitamente e liste o que precisaria estar disponível para rodar.

## 6. Sinalização de gaps

Ao final, reporte:

- **Cobertura estimada**: quais caminhos estão cobertos e quais ficaram de fora (e por quê)
- **O que não foi testado**: se alguma parte ficou sem teste por limitação de ambiente ou complexidade, nomeie explicitamente — não deixe gaps implícitos
- **Testes frágeis**: se algum teste depende de ordem de execução, tempo de sistema ou dados externos sem controle, sinalize como frágil e sugira como torná-lo determinístico
