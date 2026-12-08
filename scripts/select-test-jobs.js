#!/usr/bin/env node

'use strict';

/**
 * Says which test jobs a change can break, so that a pull request runs only those.
 *
 * The jobs are the ones of `.github/workflows/tests.yml`: `shell` (repository scripts, manifests and the npm
 * launcher), `agent-ready` (the suites of the skill) and `browser` (the registration of the browser servers).
 * Each changed file adds the jobs of the first rule of `RULES` that matches its path. A file without a rule
 * selects every job, and so does a change whose files cannot be listed: a rule only exists to skip tests that
 * are known not to read the file. Every push to `main` runs everything, whatever this says.
 *
 * Usage:
 *   pnpm select-test-jobs [base-ref]   (default: origin/main)
 *
 * It compares the working tree, new files included, with the merge base. It prints `<job>=true|false` lines,
 * the format of `$GITHUB_OUTPUT`, on stdout and the reason on stderr.
 */

const childProcess = require('child_process');
const path = require('path');

const REPOSITORY_ROOT = path.join(__dirname, '..');
const DEFAULT_BASE_REFERENCE = 'origin/main';
const JOBS = ['shell', 'agent-ready', 'browser'];
const SKILL = 'plugins/golfo-agent-ready/skills/agent-ready-setup';

/** The first rule that matches a path decides its jobs. */
const RULES = [
  // agent-ready-config.bats compares this page with the one the engine generates.
  { pattern: new RegExp(`^${SKILL}/references/configuration-keys\\.md$`), jobs: ['agent-ready'] },
  // validate-portable-plugins reads the manifests, the skill and any SKILL.md nested in it, which Hermes would
  // install as another skill.
  { pattern: new RegExp(`^${SKILL}/((evals|references)/(.+/)?)?SKILL\\.md$`), jobs: ['shell'] },
  { pattern: /^plugins\/golfo-agent-ready\/(\.claude-plugin\/|\.codex-plugin\/)?plugin\.json$/, jobs: ['shell'] },
  // Documentation and evals, which no test reads. The Markdown under assets/ is what the engine installs.
  { pattern: new RegExp(`^${SKILL}/(references/.+\\.md|evals/.+|AGENTS\\.md|CLAUDE\\.md)$`), jobs: [] },
  { pattern: /^plugins\/golfo-agent-ready\/references\/.+\.md$/, jobs: [] },
  { pattern: /^(docs\/.+\.md|packages\/agent-ready\/README\.md|[^/]+\.md|LICENSE)$/, jobs: [] },
  { pattern: new RegExp(`^${SKILL}/tests/browser-tools\\.spec\\.py$`), jobs: ['browser'] },
  { pattern: new RegExp(`^${SKILL}/tests/[^/]+\\.bats$`), jobs: ['agent-ready'] },
  { pattern: /^packages\/agent-ready\//, jobs: ['shell'] },
  { pattern: /^tests\/[^/]+\.bats$/, jobs: ['shell'] },
  {
    pattern: /^scripts\/(check-version-bump|create-version|validate-portable-plugins|lib\/[^/]+)\.js$/,
    jobs: ['shell'],
  },
];

/**
 * Runs Git in the repository and returns the paths it prints, separated by NUL.
 *
 * @param {string[]} args Git arguments.
 * @returns {string[]} Paths, relative to the root.
 */
function listPaths(args) {
  const output = childProcess.execFileSync('git', args, { cwd: REPOSITORY_ROOT, encoding: 'utf8' });
  return output.split('\0').filter(Boolean);
}

/**
 * Files that differ from the merge base. A renamed file counts with its two names.
 *
 * @param {string} baseReference Branch or commit the change starts from.
 * @returns {string[]} Paths, relative to the root.
 */
function listChangedFiles(baseReference) {
  const mergeBase = childProcess
    .execFileSync('git', ['merge-base', baseReference, 'HEAD'], { cwd: REPOSITORY_ROOT, encoding: 'utf8' })
    .trim();
  return [
    ...listPaths(['diff', '--name-only', '--no-renames', '-z', mergeBase]),
    ...listPaths(['ls-files', '--others', '--exclude-standard', '-z']),
  ];
}

/**
 * Jobs a set of changed files can break.
 *
 * @param {string[]} changedFiles Paths, relative to the root.
 * @returns {{ jobs: Set<string>, unknownFile?: string }} The jobs, and the file without a rule that selected all.
 */
function selectJobs(changedFiles) {
  const jobs = new Set();
  for (const changedFile of changedFiles) {
    const rule = RULES.find(({ pattern }) => pattern.test(changedFile));
    if (!rule) return { jobs: new Set(JOBS), unknownFile: changedFile };
    rule.jobs.forEach((job) => jobs.add(job));
  }
  return { jobs };
}

function main() {
  const baseReference = process.argv[2] || DEFAULT_BASE_REFERENCE;
  let selection;
  try {
    const changedFiles = listChangedFiles(baseReference);
    selection = selectJobs(changedFiles);
    const reason = selection.unknownFile
      ? `every job, because of ${selection.unknownFile}`
      : [...selection.jobs].join(', ') || 'no job';
    console.error(`select-test-jobs: ${changedFiles.length} changed files since ${baseReference}: ${reason}.`);
  } catch (error) {
    console.error(`select-test-jobs: every job, because the changes since ${baseReference} cannot be listed: ${error.message}`);
    selection = { jobs: new Set(JOBS) };
  }
  for (const job of JOBS) console.log(`${job}=${selection.jobs.has(job)}`);
}

main();
