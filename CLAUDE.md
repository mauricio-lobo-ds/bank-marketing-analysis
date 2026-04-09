## Objetivo

Informar como este projeto funciona e deve ser tratado — arquitetura, regras, convenções, stack, estrutura de pastas.

## Propósito do repositório

Este é o repositório central de configuração do Claude Code. Contém as definições de settings, agentes e skills usados em todos os projetos.

## Estrutura

- `.claude/CLAUDE.md` — Instruções globais aplicadas a todos os projetos (preferências pessoais de trabalho)
- `.claude/agents/` — Definições de subagentes especializados
- `.claude/skills/` — Definições de skills invocáveis
- `.claude/settings.json` — Permissões e bloqueios automáticos do Claude Code
- `arc/decisions/` — ADRs globais (decisões que afetam todos os projetos)

## Como usar em um novo projeto

1. Abra o novo projeto com o Claude Code — as configurações deste repositório são carregadas automaticamente via `~/.claude/`
2. Se o projeto tiver domínio específico (ex: DS, backend), crie um `CLAUDE.md` na raiz do projeto descrevendo arquitetura, stack e convenções locais
3. Skills e agentes daqui ficam disponíveis em qualquer projeto; skills específicas de um projeto vão no `.claude/` local
4. ADRs de projeto ficam em `arc/decisions/` na raiz do projeto; ADRs globais ficam neste repositório

## Registro de decisões arquiteturais (ADRs)

ADRs globais (que afetam todos os projetos) ficam em `arc/decisions/` neste repositório.
ADRs de projeto ficam em `arc/decisions/` na raiz do projeto específico.

Use o template em `arc/decisions/ADR-0000-template.md` como base. As instruções completas de quando e como criar ADRs estão em `.claude/CLAUDE.md`.

## Hierarquia de configuração

`.claude/CLAUDE.md` (global, este repo) → `CLAUDE.md` (raiz do projeto) → `src/CLAUDE.md` (subpasta)

Projeto sempre pode sobrescrever o global.
