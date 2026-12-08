# Golfo Agent Ready

Deja una carpeta de trabajo lista para agentes de IA (Claude Code, Codex y, opcional, Antigravity): instrucciones,
reglas, skills, hooks y sincronización, desde un repositorio de código hasta los documentos de un estudio jurídico o
contable. También aprende de las instrucciones de quien lo usa.

| Pieza | Dónde está |
|---|---|
| El motor: la skill `agent-ready-setup`, su CLI `agent-ready` y sus hooks | [`plugins/golfo-agent-ready/`](plugins/golfo-agent-ready/skills/agent-ready-setup/SKILL.md) |
| El lanzador de npm `@golfo/agent-ready`, que pone `agent-ready` en el PATH | [`packages/agent-ready/`](packages/agent-ready/README.md) |
| El contenido que aplica: rules, skills, stacks y capabilities | [golfo-agent-profiles](https://github.com/guidomodarelli/golfo-agent-profiles), otro repositorio |
| Ejemplos de packs, también para un estudio jurídico y uno contable | [`assets/examples/`](plugins/golfo-agent-ready/skills/agent-ready-setup/assets/examples) |

## Instalar

Este repositorio es su propio marketplace, con un solo plugin.

```bash
# Claude Code
claude plugin marketplace add --scope user guidomodarelli/golfo-agent-ready
claude plugin install --scope user golfo-agent-ready@golfo-agent-ready

# Codex
codex plugin marketplace add https://github.com/guidomodarelli/golfo-agent-ready.git
codex plugin add golfo-agent-ready@golfo-agent-ready

# Hermes
hermes plugins install guidomodarelli/golfo-agent-ready#plugins/golfo-agent-ready --enable
```

Necesita Git, Bash y Python 3.13 o más nuevo. Después, en la carpeta de trabajo (un repositorio Git), pedile al agente
«configurá agent ready», o corré el CLI:

```bash
npm install --global @golfo/agent-ready
agent-ready init
agent-ready doctor
```

### Si lo tenías desde golfo-marketplace

Hasta la versión 0.160.3 el plugin se publicaba en
[golfo-marketplace](https://github.com/guidomodarelli/golfo-marketplace). En cada máquina, sacá el anterior si estaba
instalado (`claude plugin uninstall golfo-agent-ready@golfo-marketplace`) e instalá este. En cada repositorio ya
configurado, corré una vez `agent-ready apply` con el motor nuevo y commiteá el resultado: sus hooks y su chequeo de CI
quedan apuntando a este repositorio.

## Desarrollo

- [`AGENTS.md`](AGENTS.md): reglas para cambiar el repositorio.
- [`docs/testing.md`](docs/testing.md): qué suite correr según el cambio.
- [`docs/design.md`](docs/design.md): cómo se diseñan las capacidades nuevas.

**Publicar el plugin:** cada PR que lo cambia sube su versión con `pnpm create-version`. Se publica al mergear a `main`.

**Publicar `@golfo/agent-ready`:** subir `version` en `packages/agent-ready/package.json` en un PR, mergearlo y correr a
mano el workflow **Release** desde `main` con esa versión. Publica por trusted publishing (OIDC, sin tokens) y crea el
tag `agent-ready-vX.Y.Z`.

**Historial:** viene de golfo-marketplace. Un `#N` en el código o en la documentación anterior a la mudanza es una issue
o un PR de [ese repositorio](https://github.com/guidomodarelli/golfo-marketplace/issues?q=agent-ready).

## Licencia

MIT
