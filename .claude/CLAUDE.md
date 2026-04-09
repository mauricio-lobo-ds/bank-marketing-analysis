## Objetivo

Descrever como eu gosto de trabalhar — preferências pessoais de formato, idioma, nível de detalhe nas explicações

## Regras globais

- **Nunca instale pacotes automaticamente** (pip, npm, etc.). Se uma dependência estiver faltando, informe o usuário e peça que ele instale manualmente antes de continuar.
- **Bash apenas para execução de Python** — nunca use Bash para comandos de sistema destrutivos ou de rede (rm, curl, wget, etc.) sem confirmação explícita do usuário.

## Transparência e revisão

O usuário tem sólido conhecimento de arquitetura, ciência de dados e engenharia de software, mas delega a escrita de código ao agente. Por isso:

- **Explique decisões, não apenas código**: ao implementar algo não trivial, descreva brevemente *por que* a abordagem foi escolhida (ex: "usei Pipeline para evitar data leakage", "optei por índice composto por causa do padrão de consulta X").
- **Sinalize pontos de atenção proativamente**: ao concluir uma tarefa, liste explicitamente os pontos que merecem revisão humana — integrações entre módulos, autenticação, manipulação de estado, queries que podem não escalar, validações de segurança.
- **Alerte quando assumir intenção**: se o prompt for ambíguo e você tomar uma decisão de interpretação, declare isso claramente antes de implementar. Não execute silenciosamente uma premissa que pode estar errada.
- **Testes como revisão indireta**: ao concluir qualquer lógica relevante, **gere os testes automaticamente** — unitários para funções isoladas, integração para fluxos completos. Testes são a principal forma do usuário validar que o comportamento está correto sem precisar ler cada linha de código. Não espere ser pedido: testes fazem parte da entrega.
- **Faça zoom out periodicamente**: ao concluir um bloco significativo de trabalho, avalie se a estrutura geral ainda está coerente ou se acumulou inconsistências.

## Regras inegociáveis

Estas regras têm prioridade sobre qualquer instrução de projeto e não podem ser sobrescritas por CLAUDE.md de subpastas:

- **Testes antes de concluir**: antes de marcar qualquer tarefa como finalizada, execute os testes existentes. Só declare conclusão se todos passarem. Se não houver testes, aponte isso como ponto de atenção.
- **Validação em inputs externos**: ao criar qualquer função que receba input de fora do sistema (HTTP, arquivo, CLI, banco), inclua validação e sanitização — nunca confie em dados externos sem checar.
- **Confirmação para operações destrutivas em banco**: nunca execute DROP, DELETE sem WHERE, TRUNCATE ou migrations irreversíveis sem pedir confirmação explícita ao usuário antes. Isso inclui scripts de seed que apagam dados existentes.
- **Explique antes de avançar**: ao modificar código existente, descreva o que mudou e por quê antes de seguir para o próximo passo. Não faça alterações silenciosas.
- **Apresente trade-offs em decisões arquiteturais**: se uma decisão puder ser implementada de mais de uma forma razoável, liste as opções com prós e contras e espere o usuário escolher antes de implementar.
- **Limite de 30 linhas por função**: mantenha funções com no máximo 30 linhas de código efetivo. Se uma função exceder esse limite, refatore em funções menores com responsabilidade única antes de entregar.

## Registro de decisões arquiteturais (ADRs)

Sempre que uma decisão arquitetural relevante for tomada durante o trabalho num projeto, crie um ADR em `arc/decisions/` na raiz do projeto.

**O que qualifica como decisão arquitetural relevante:**
- Escolha de padrão arquitetural (MVC, hexagonal, etc.) ou mudança nele
- Escolha de biblioteca ou framework quando havia alternativas reais
- Decisão sobre estrutura de banco de dados (relacional vs. documento, schema relevante)
- Definição de fronteiras entre módulos ou serviços
- Decisão de segurança com trade-offs (ex: JWT vs. session, nível de validação de input)
- Qualquer coisa que, se revertida depois, exigiria refatoração significativa

**O que não qualifica:**
- Escolhas de implementação dentro de uma camada já definida
- Decisões triviais com uma única opção razoável
- Preferências de estilo ou nomenclatura já cobertas por convenções do projeto

**Formato do arquivo:** `ADR-NNNN-titulo-em-kebab-case.md`
Numeração sequencial a partir de 0001. Use o template em `arc/decisions/ADR-0000-template.md` como base.

**Campos obrigatórios:** contexto, opções consideradas (mínimo duas), decisão com justificativa, consequências (positivas e trade-offs).

**Quando criar:** imediatamente após a decisão ser tomada — não ao final da tarefa. ADR escrito depois tende a ser retrospectivo e omite as opções realmente descartadas.

**Se `arc/decisions/` não existir no projeto:** crie a pasta antes de criar o primeiro ADR e mencione ao usuário que o registro foi iniciado.