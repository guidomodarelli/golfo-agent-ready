# Tests

```bash
pnpm install --frozen-lockfile
pnpm run setup:browser-tests   # Python 3.13+, instala tomlkit en un venv local
pnpm run test                  # todas las suites
```

La lista de suites vive en `package.json`, y la CI usa esos mismos scripts. Para correr bats a mano, usar
`bash scripts/run-bats.sh <opciones> <archivos>` y no `pnpm exec bats`, que en Windows abre un proceso por comando.

Las suites de `agent-ready-setup` proyectan el pack oficial de contenido
([golfo-agent-profiles](https://github.com/guidomodarelli/golfo-agent-profiles)) en el tag de `tests/content-pack.ref` de la
skill. `tests/prepare-content-pack.sh` lo clona una sola vez en `node_modules/.cache/agent-ready-content-pack/`: la primera
corrida necesita red y las siguientes no.

## Qué prueban

Los tests de `agent-ready-setup` no usan IA. Cada uno crea un repositorio vacío en una carpeta temporal, corre el motor real
(`bootstrap.sh`, los hooks, el CLI `agent-ready`) y revisa los archivos, los mensajes y el código de salida. `claude`, `codex`
y `agy` son programas falsos con respuestas fijas, así que un test no gasta tokens y da siempre lo mismo. Las evals
(`evals/`) sí llaman a un modelo: miden si un agente sigue la skill, se corren a mano y no son parte de la CI.

## Cómo corren

`pnpm run test:agent-ready` corre todas las suites de la skill con `scripts/run-bats.sh --workers auto`: abre un bats por CPU y
reparte los tests entre ellos. Con `--shard 2/3` corre solo una parte, que es como la CI los divide entre sus jobs. Una suite
nueva en `tests/` entra sola, y la corrida falla si no corrieron exactamente los tests repartidos.

Cada test tiene un timeout de 30 segundos en `test:shell` y 120 en `test:agent-ready`. Las suites corren con `LC_ALL=C.UTF-8`, porque sin
UTF-8 bats no ejecuta los tests cuyo nombre lleva tildes.

## Qué suite correr según el cambio

En local en Windows, las suites de agent-ready-setup tardan mucho. Cada test ejecuta bootstrap y sync
completos, y en Git Bash cada proceso cuesta unos 40 ms. Corridas en serie con `scripts/run-bats.sh` ([golfo-marketplace#95](https://github.com/guidomodarelli/golfo-marketplace/issues/95));
`bootstrap.bats` y `merge-instructions.bats` suman sus áreas, corridas de a una:

| Suite | Tests | En serie |
|---|---|---|
| `bootstrap.bats` | 133 | ~32 min |
| `agent-ready-state.bats` | 52 | ~14 min |
| `merge-instructions.bats` | 35 | ~3 min |

En paralelo mejora poco: con 8 procesos de bats, `merge-instructions.bats` baja solo ×1,5, porque cada test
se vuelve más lento. Durante una tarea, corré solo lo que cubre el cambio y dejá la suite completa a la CI:

| Cambio | Comando local |
|---|---|
| La ref del pack de contenido de los tests (`tests/content-pack.ref`) o el bloque gestionado de `AGENTS.md` | `bash scripts/run-bats.sh plugins/golfo-agent-ready/skills/agent-ready-setup/tests/merge-instructions.bats` y `bash scripts/run-bats.sh --filter 'rules' plugins/golfo-agent-ready/skills/agent-ready-setup/tests/bootstrap.bats` (las rules y el template viven en [golfo-agent-profiles](https://github.com/guidomodarelli/golfo-agent-profiles)) |
| Un flujo puntual de `agent-ready-setup` | `bash scripts/run-bats.sh --filter '<parte del nombre del test>' plugins/golfo-agent-ready/skills/agent-ready-setup/tests/bootstrap.bats` |
| Scripts de bash de `agent-ready-setup` (`scripts/*.sh`, `assets/common/hooks/*.sh`) | el área de `bootstrap.bats` o de `merge-instructions.bats` que cubre el script ([Áreas](#áreas-de-bootstrapbats-y-merge-instructionsbats)); la suite entera, en la CI |
| Profiles, manifest, lockfile u ownership de `agent-ready-setup` (`scripts/agent-ready-state.py`, `scripts/agent_ready_*.py`, `assets/providers.json`) | `bash scripts/run-bats.sh plugins/golfo-agent-ready/skills/agent-ready-setup/tests/agent-ready-state.bats` y las áreas `area:projection` y `area:managed-assets` de `bootstrap.bats` |
| Configuración por capas de `agent-ready-setup` (`assets/config/*.schema.json`, `scripts/agent_ready_config.py`) | `bash scripts/run-bats.sh plugins/golfo-agent-ready/skills/agent-ready-setup/tests/agent-ready-config.bats` |
| CLI `agent-ready` (`scripts/agent-ready`, `scripts/agent_ready_cli.py`) | `bash scripts/run-bats.sh plugins/golfo-agent-ready/skills/agent-ready-setup/tests/agent-ready-cli.bats` |
| Caché de las revisiones de IA de `agent-ready-setup` (`assets/common/hooks/review-cache.py`, `harness-review.py`, `check-harness-consistency.sh`) | `bash scripts/run-bats.sh plugins/golfo-agent-ready/skills/agent-ready-setup/tests/agent-ready-reviews.bats`, y para la revisión de `AGENTS.md` también `merge-instructions.bats` |
| Rules atómicas de `agent-ready-setup` (`scripts/agent_ready_rules.py`, `agent-ready rules`) | `bash scripts/run-bats.sh plugins/golfo-agent-ready/skills/agent-ready-setup/tests/agent-ready-rules.bats` |
| Aprendizaje de `agent-ready-setup` (`scripts/agent_ready_learning.py`, `agent-ready learn`) | `bash scripts/run-bats.sh plugins/golfo-agent-ready/skills/agent-ready-setup/tests/agent-ready-learning.bats plugins/golfo-agent-ready/skills/agent-ready-setup/tests/agent-ready-learning-reorganize.bats plugins/golfo-agent-ready/skills/agent-ready-setup/tests/agent-ready-learning-share.bats` |
| El contenido de `agent-ready-setup` (`sources.golfo`, `scripts/agent_ready_content.py`) | `bash scripts/run-bats.sh plugins/golfo-agent-ready/skills/agent-ready-setup/tests/agent-ready-content.bats` |
| Conflictos semánticos entre rules gestionadas y propias de `agent-ready-setup` (`scripts/agent_ready_conflicts.py`) | `bash scripts/run-bats.sh plugins/golfo-agent-ready/skills/agent-ready-setup/tests/agent-ready-conflicts.bats` |
| Archivos de CI por proveedor de `agent-ready-setup` (`assets/ci/`, `ci.provider`, `agent-ready ci setup`) | `bash scripts/run-bats.sh plugins/golfo-agent-ready/skills/agent-ready-setup/tests/agent-ready-ci.bats` |
| Herramientas de un pack y política de seguridad de `agent-ready-setup` (`scripts/agent_ready_pack_tools.py`, `agent-ready trust`) | `bash scripts/run-bats.sh plugins/golfo-agent-ready/skills/agent-ready-setup/tests/agent-ready-pack-tools.bats` |
| Lanzador de npm (`packages/agent-ready/`) | `pnpm run test:agent-ready-launcher` |
| `create-version`, `check-version-bump`, `validate-portable-plugins` o `run-bats.sh` | `pnpm run test:shell` |
| Frontmatter de la skill o un `plugin.json` | `pnpm validate-portable-plugins` |

Anteponé `LC_ALL=C.UTF-8` a cada `bats` (ver más arriba). En Windows, `bats --jobs` no funciona:
Git Bash no trae `flock` ni GNU `parallel`. Usá `--workers`, que no los necesita.

La CI (`.github/workflows/tests.yml`) corre en cada pull request solo los jobs que el cambio puede romper, y todos en cada push
a `main`. Los elige `scripts/select-test-jobs.js` según los archivos que cambiaron: uno de documentación no corre ninguno, y
uno del motor, de la CI o sin regla corre todos. Para ver qué correría tu rama: `pnpm select-test-jobs`. El check `Tests`
exige que pasen los elegidos. No hay una selección por módulo del motor porque ahorraría poco: casi todos los tests instalan
Agent Ready completo, así que pasan por los mismos módulos.

Los tests se repiten en Linux, macOS y Windows, que es donde aparecen los errores distintos, siempre
con Python 3.13, el más viejo que acepta el motor. En Windows no corren `bootstrap.bats` ni `merge-instructions.bats`, por
lo que tardan.

`pnpm run test:browser` ejecuta pruebas de registro browser desde el venv local,
sin descargar dependencias. La prueba de lanzamiento real es opt-in mediante
`AGENT_READY_SETUP_BROWSER_SMOKE_ROOT` (directorio administrado de herramientas)
y `AGENT_READY_SETUP_BROWSER_SMOKE_EXECUTABLE` (path de Chromium instalado).
Los tests comunes usan parser TOML real; instalación de paquetes y browsers queda
fuera de la suite aislada.

## Áreas de `bootstrap.bats` y `merge-instructions.bats`

Cada test de esas dos suites lleva un tag de área (`# bats test_tags=area:<área>`). Corré la del cambio con
`--filter-tags`, y una más si el cambio toca dos áreas. En local en Windows, los tests de cada área suman menos de
5 minutos: la columna «En Windows» es lo que tardó cada área corrida sola con `scripts/run-bats.sh` en golfo-marketplace#95,
contando el arranque de bats.

```bash
LC_ALL=C.UTF-8 bash scripts/run-bats.sh --filter-tags area:skill-source plugins/golfo-agent-ready/skills/agent-ready-setup/tests/bootstrap.bats
```

| Suite | Área | Qué cubre | Archivos | Tests | En Windows |
|---|---|---|---|---|---|
| `bootstrap.bats` | `area:session-start` | SessionStart y el registro de los servidores MCP del browser | `assets/common/hooks/sync-marketplace.sh`, `scripts/setup-browser-tools.py` | 5 | ~1,4 min |
| `bootstrap.bats` | `area:cli` | argumentos, flags y salidas de bootstrap y del hook, y qué provider se usa | `scripts/bootstrap.sh`, `scripts/resolve-provider.sh` | 13 | <1 min |
| `bootstrap.bats` | `area:pr-template` | el template de PR de GitHub y su bloque gestionado | `scripts/managed-block.sh` | 5 | ~1,4 min |
| `bootstrap.bats` | `area:projection` | los árboles de Claude, `.agents` y Codex, y que un segundo apply no cambie nada | `scripts/bootstrap-asset-projection.sh` | 5 | <1 min |
| `bootstrap.bats` | `area:stacks` | las rules y los adaptadores de cada stack | `scripts/bootstrap-asset-projection.sh`, el pack de contenido | 2 | ~1,5 min |
| `bootstrap.bats` | `area:browser-rule` | la rule del browser en cada stack, con los dos providers | `scripts/bootstrap-asset-projection.sh` | 1 | ~1,5 min |
| `bootstrap.bats` | `area:adapters` | los adaptadores de skills y el registro de agents y commands en Claude | `scripts/bootstrap-asset-projection.sh` | 4 | <1 min |
| `bootstrap.bats` | `area:settings` | el merge de los settings de Claude con lo propio del proyecto | `scripts/merge-managed-settings.py` | 5 | ~1,6 min |
| `bootstrap.bats` | `area:autonomous-sync` | la sync en segundo plano: settings y copias de Claude | `assets/common/hooks/sync-marketplace.sh` | 2 | ~1,1 min |
| `bootstrap.bats` | `area:claude-views` | las vistas de `.claude/` de las rules gestionadas y propias | `scripts/asset-sync-common.sh` | 3 | ~1,2 min |
| `bootstrap.bats` | `area:instructions-root` | `AGENTS.md` y el proxy `CLAUDE.md` de la raíz | `scripts/instruction-normalization.sh`, `scripts/normalize-instructions.sh` | 9 | ~1,3 min |
| `bootstrap.bats` | `area:instructions-nested` | los pares anidados y el `CLAUDE.md` de `.claude/` | `scripts/instruction-normalization.sh` | 5 | ~1,5 min |
| `bootstrap.bats` | `area:instructions-edge` | mayúsculas distintas, archivos ignorados por Git y raíces symlink | `scripts/instruction-normalization.sh` | 9 | ~1,2 min |
| `bootstrap.bats` | `area:harness-hooks` | el hook que revisa una rule editada, en Claude y en Codex | `assets/common/hooks/harness-review.py`, `check-harness-consistency.sh` | 6 | ~1,5 min |
| `bootstrap.bats` | `area:codex-hooks` | la instalación de los hooks de Codex | `scripts/asset-sync-common.sh` (`sync_codex_hooks`) | 1 | ~1,4 min |
| `bootstrap.bats` | `area:codex-hooks-merge` | el merge de `.codex/hooks.json` con lo propio del proyecto | `scripts/merge-codex-hooks.py` | 6 | ~1,8 min |
| `bootstrap.bats` | `area:marketplace-upgrade` | el upgrade del marketplace y su ventana de una hora | `scripts/bootstrap.sh` (`upgrade_marketplace`), `sync-marketplace.sh` | 8 | ~1,6 min |
| `bootstrap.bats` | `area:skill-source` | qué versión de la caché de plugins usa bootstrap | `scripts/bootstrap-skill-source.sh` | 4 | ~1,3 min |
| `bootstrap.bats` | `area:skill-snapshot` | el snapshot del marketplace contra la caché de plugins, y `--skill-dir` | `scripts/bootstrap-skill-source.sh` | 3 | <1 min |
| `bootstrap.bats` | `area:sync-hook-cache` | qué versión usa el hook de sync: caché o snapshot | `assets/common/hooks/agent-ready-skill-source.sh`, `sync-marketplace.sh` | 4 | ~1,6 min |
| `bootstrap.bats` | `area:sync-hook-codex` | los marketplaces locales y Git de Codex en el hook de sync | `assets/common/hooks/agent-ready-skill-source.sh` | 4 | ~1 min |
| `bootstrap.bats` | `area:sync-hook` | el hook de sync sin bootstrap: helpers, escrituras atómicas y locks | `assets/common/hooks/sync-marketplace.sh`, `scripts/asset-sync-common.sh` | 11 | ~1,6 min |
| `bootstrap.bats` | `area:managed-assets` | las actualizaciones de assets gestionados, sus diffs y los destinos inseguros | `scripts/bootstrap-asset-projection.sh` (`sync_file`) | 7 | ~1,6 min |
| `bootstrap.bats` | `area:hard-links` | las vistas como hard links: cuándo se usan, se relinkean y se podan | `scripts/asset-sync-common.sh` | 6 | ~1,3 min |
| `bootstrap.bats` | `area:relink-hook` | el hook de git que relinkea las vistas después de un `git reset` | `scripts/asset-sync-common.sh` (`install_hard_link_git_hook`) | 5 | ~1,1 min |
| `merge-instructions.bats` | `area:managed-block` | el bloque gestionado de `AGENTS.md`, sus rules y las secciones de los stacks | `scripts/managed-block.sh`, `scripts/merge-instructions.sh` | 13 | <1 min |
| `merge-instructions.bats` | `area:review` | la revisión de IA de `AGENTS.md`, su caché y sus rechazos | `scripts/merge-instructions.sh` | 15 | ~1,6 min |
| `merge-instructions.bats` | `area:merge-safety` | el reemplazo atómico, los locks y el orden del hook de sync | `scripts/merge-instructions.sh`, `sync-marketplace.sh` | 7 | <1 min |

Un test nuevo lleva el tag del área que cubre. Si un área pasa de 5 minutos, partila en dos que tengan sentido por sí
solas.
