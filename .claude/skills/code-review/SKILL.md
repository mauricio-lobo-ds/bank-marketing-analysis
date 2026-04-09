---
name: code-review
description: >
  Revisão automática de código pós-implementação. Use esta skill após qualquer
  implementação relevante — nova funcionalidade, refatoração, correção de bug ou
  adição de integração externa. Verifica qualidade, segurança, performance e
  consistência arquitetural, e gera um resumo executivo do impacto das mudanças.
---

Execute uma revisão completa do código que acabou de ser implementado ou modificado. Siga os blocos abaixo em ordem e apresente um relatório estruturado ao final.

## 1. Tratamento de erros em chamadas externas

Inspecione cada ponto de integração com sistemas externos — chamadas HTTP/REST, consultas a banco de dados, leitura/escrita em filesystem, filas de mensagens, SDKs de terceiros:

- Há `try/except` (ou equivalente) cobrindo cada chamada?
- Erros de rede e timeout estão sendo tratados separadamente de erros de lógica?
- Em caso de falha, o sistema falha de forma segura (fail-safe) ou propaga exceção sem contexto?
- Há logging do erro com informação suficiente para debugar em produção?

Liste cada chamada externa encontrada e classifique: **OK**, **Atenção** (tratamento parcial) ou **Risco** (sem tratamento).

## 2. Performance

Analise o código em busca de padrões conhecidos de degradação:

- **Queries N+1**: há loops que disparam queries dentro de iterações? Sugira eager loading ou batch.
- **Loops desnecessários**: há operações O(n²) onde uma estrutura de dados melhor resolveria?
- **Ausência de índices**: há filtros ou JOINs em colunas que provavelmente não têm índice? Sinalize colunas candidatas.
- **Carregamento excessivo em memória**: há leitura de datasets grandes sem paginação ou streaming?
- **Chamadas síncronas bloqueantes** onde operações paralelas seriam mais adequadas?

Para cada problema encontrado, descreva o impacto esperado em escala (ex: "com 10k registros, isso gera 10k queries adicionais").

## 3. Segurança — credenciais e secrets

Examine todo o código modificado:

- Há strings hardcoded que parecem senhas, tokens, API keys, connection strings ou chaves privadas?
- Variáveis com nomes como `password`, `secret`, `token`, `key`, `api_key` estão sendo lidas de variáveis de ambiente ou cofre de secrets — ou estão literais no código?
- Há dados sensíveis sendo logados (PII, tokens, payloads de autenticação)?
- Inputs externos estão sendo usados diretamente em queries SQL, comandos shell ou caminhos de arquivo sem sanitização?

Classifique cada achado como **Bloqueante** (não deve ir para produção assim) ou **Recomendação**.

## 4. Consistência arquitetural

Verifique se a implementação está alinhada com as regras definidas no `CLAUDE.md` do projeto:

- A solução respeita a separação de responsabilidades definida na arquitetura?
- Alguma função ultrapassa 30 linhas de código efetivo?
- Foram criadas abstrações desnecessárias para um uso único?
- A nomenclatura está consistente com o restante do projeto (snake_case, convenções de módulos, etc.)?
- Se há testes, eles cobrem os caminhos críticos (happy path + principais erros)?
- Se não há testes, isso está sendo sinalizado?

## 5. Resumo executivo

Ao final, gere um resumo em linguagem direta — escrito para o dono do projeto entender o impacto sem precisar ler o código:

```
## O que foi feito
[2-4 frases descrevendo a mudança em termos de comportamento e propósito — não de implementação]

## O que mudou de fato no sistema
[Bullet points: quais fluxos foram afetados, quais dados são lidos/escritos, quais integrações foram tocadas]

## Pontos que precisam da sua atenção
[Lista priorizada: Bloqueantes primeiro, depois Atenções, depois Recomendações]

## O que ainda não foi feito (se aplicável)
[O que ficou fora do escopo desta implementação e pode ser relevante]
```

Não use jargão técnico desnecessário no resumo executivo. Se algo for complexo, use uma analogia simples.
