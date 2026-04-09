# ADR-0001 — Estrutura do workspace de configuração Claude Code

**Data:** 2026-03-30
**Status:** Aceita
**Contexto do projeto:** MyClaude — repositório de configuração global do Claude Code

---

## Contexto

O Claude Code permite personalização via arquivos `.claude/` em qualquer repositório. Sem uma estrutura central, configurações, skills e agentes tendem a se fragmentar por projetos específicos, ficam difíceis de manter e não são reaproveitados entre projetos. É necessário um repositório central que sirva como base reutilizável para todos os projetos.

## Opções consideradas

### Opção A — Configurações por projeto
Cada projeto mantém seu próprio `.claude/` com tudo que precisa.

**Prós:**
- Configurações isoladas e específicas por projeto
- Sem risco de configuração global afetar projetos incorretamente

**Contras:**
- Duplicação massiva de skills e agentes genéricos
- Inconsistência entre projetos ao longo do tempo
- Dificuldade de atualizar um comportamento global (exige mudança em N repos)

### Opção B — Repositório central de configuração
Um repositório dedicado (`MyClaude`) contém as configurações globais. Projetos herdam via `.claude/CLAUDE.md` e podem sobrescrever localmente quando necessário.

**Prós:**
- Skills e agentes genéricos definidos uma vez, usados em todos os projetos
- Evolução centralizada: atualizar aqui reflete em todos os projetos
- Separação clara entre "regras globais" e "regras de projeto"

**Contras:**
- Requer disciplina para não colocar configurações de projeto específico aqui
- Mudanças globais podem ter efeito colateral em projetos não antecipados

## Decisão

Escolhemos a Opção B. Um repositório central é superior dado que o perfil de uso é um único desenvolvedor com múltiplos projetos — o custo de manutenção fragmentada supera o risco de efeitos colaterais globais, que são mitigados pela hierarquia de CLAUDE.md (projeto sobrescreve global).

## Consequências

**Positivas:**
- Skills como `code-review`, `testing`, `architecture-guard` e `security-reviewer` disponíveis em todos os projetos automaticamente
- Regras inegociáveis (segurança, testes, banco) aplicadas globalmente sem configuração por projeto
- ADRs globais documentados neste repositório; ADRs de projeto ficam em `arc/decisions/` local

**Negativas / trade-offs:**
- Skills muito específicas de um projeto não devem vir aqui — requer julgamento a cada adição

**Neutras / pontos de atenção:**
- A hierarquia é: `.claude/CLAUDE.md` (global) → `CLAUDE.md` (projeto raiz) → `src/CLAUDE.md` (subpasta). Projeto sempre pode sobrescrever global.
- Agents e skills de domínio específico (ex: `ds-*`) ficam aqui pois o usuário trabalha com DS em múltiplos projetos.

## Revisão futura

Revisar se o número de skills/agentes crescer a ponto de criar conflitos entre projetos com stacks muito diferentes.
