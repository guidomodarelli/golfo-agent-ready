# golfo-agent-ready

Motor de Agent Ready: un solo plugin (`plugins/golfo-agent-ready`, con la skill `agent-ready-setup`) para Claude Code,
Codex y Hermes, y el paquete npm que lo lanza (`packages/agent-ready`). El repositorio es también su marketplace. El mapa
y la instalación están en [README.md](README.md).

## Reglas

1. **El motor acá, el contenido en su pack.** Las rules, las skills de stack, el catálogo de profiles y el template de
   `AGENTS.md` viven en [golfo-agent-profiles](https://github.com/guidomodarelli/golfo-agent-profiles).
2. **Antes de tocar la skill,** leer
   [su `AGENTS.md`](plugins/golfo-agent-ready/skills/agent-ready-setup/AGENTS.md): paridad de providers, independencia del
   sync, entry points y evals.
3. **Todo cambio bajo la carpeta de la skill** pasa por `/skill-creator`, lleva sus evals en `evals/eval-config.json` y
   cierra con `/skill-optimizer mode=audit` (plugin `golfo-kit` de golfo-marketplace). Excepción: un cambio solo de
   `version`.
4. **`SKILL.md` sigue la [especificación de Agent Skills](https://agentskills.io/specification):** `name` igual a su
   carpeta y `description` de 1 a 1024 caracteres. `pnpm validate-portable-plugins` lo verifica.
5. **Cada PR que cambia el plugin sube su versión** en los tres manifests (`.claude-plugin/plugin.json`,
   `.codex-plugin/plugin.json` y `plugin.json`) con `pnpm create-version`. La CI lo exige, salvo en `tests/` y `evals/`.
   Los `marketplace.json` no llevan `version` en la entrada del plugin.
6. **El nombre del marketplace (`golfo-agent-ready`), la URL del repositorio y la ruta `plugins/golfo-agent-ready` son un
   contrato:** los hooks y el chequeo de CI ya copiados en cada repositorio configurado los usan para actualizarse.
   Cambiar uno los deja sin actualizaciones.
7. **Nada de un cliente entra acá.** El repositorio es público: ni nombres, ni documentos, ni reglas propias de un
   cliente. Eso va en su repositorio o en un pack privado.
8. **Lo determinista va en un script con tests,** no en prosa que el agente reinterpreta en cada corrida.
9. **No crear subagentes** salvo pedido explícito del usuario.

## Tests

- **Cada test atrapa un bug concreto.** Antes de escribirlo, nombrar ese bug; si no se puede, no escribirlo. No agregar
  snapshots, tests de «corre sin romperse», de textos, de «se llamó a X», con casi todo simulado, de código trivial ni
  otro test del mismo camino: sumar el caso al que ya existe.
- **Uno de bajo valor se borra, no se reescribe.** Lo decide el agente cuando lo encuentra al tocar esa suite. El PR dice
  qué tests borró y por qué.
- **Rápidos y paralelos:** cada test con su carpeta temporal y sus datos, sin estado compartido, sin red y sin depender de
  los programas ni de la configuración de la máquina. Nada de esperas fijas: esperar la condición.
- **Correr solo los que el cambio puede romper** (*regression test selection*), en local y en la CI de cada PR. Un cambio
  de documentación no corre ninguno, salvo los que leen ese documento. Ante la duda se corre todo: un archivo desconocido,
  código compartido, dependencias o la configuración de la CI. Cada push a `main` corre la suite completa.
- **En la CI,** los tests se repiten por sistema operativo y no por versión de Python, y `scripts/run-bats.sh` los reparte
  entre jobs y CPU. Ningún job debería pasar de 25 minutos. Antes de sumar jobs, mirar el límite de jobs simultáneos del
  plan de GitHub: con la cola llena, conviene bajar el trabajo total. Medir antes y después de cada optimización.

## Trabajar en el repositorio

- **Herramientas:** Node 24 (`.nvmrc`) y pnpm 12; `pnpm install` trae bats.
- **Tests:** correr solo la suite que cubre el cambio ([docs/testing.md](docs/testing.md)). La CI corre todas.
- **Evals:** se corren con `run-evals`, el runner de golfo-marketplace (`skill-eval-runner/install.sh`).
- **Diseño de una capacidad nueva:** leer antes [docs/design.md](docs/design.md).
- **Una sola fuente:** cada dato vive en un archivo y los demás lo enlazan. `plugins/golfo-agent-ready/references/agent-capabilities.md`
  es una copia de `shared/references/agent-capabilities.md` de golfo-marketplace: un cambio se hace allá y se copia acá.
- **Instrucciones:** `AGENTS.md` es la fuente; el `CLAUDE.md` de al lado solo lo importa.
- **Ramas y merge:** rama `feature/<tema>`, PR y merge commit.
