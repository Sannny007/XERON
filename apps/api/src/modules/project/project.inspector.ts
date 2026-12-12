import { readdir, readFile, stat } from 'node:fs/promises';
import path from 'node:path';
import { spawn } from 'node:child_process';

export interface ProjectFile {
  path: string;
  type: 'file' | 'directory';
  size?: number;
}

export interface GitChange {
  status: string;
  path: string;
}

export interface ProjectReport {
  root: string;
  scannedAt: string;
  files: ProjectFile[];
  git: {
    branch: string;
    changes: GitChange[];
    recentCommits: string[];
  };
  documentation: {
    handoff: string | null;
    readme: string | null;
  };
  packageScripts: Record<string, string>;
  warnings: string[];
}

const IGNORED_DIRECTORIES = new Set([
  '.git',
  'node_modules',
  'dist',
  'build',
  '.next',
  '.venv',
  '__pycache__',
  'coverage',
]);

const SENSITIVE_NAMES = new Set([
  '.env',
  '.env.local',
  '.env.production',
  'id_rsa',
  'id_ed25519',
]);

const MAX_FILES = 5000;
const MAX_DOCUMENT_BYTES = 100_000;

function runGit(root: string, args: string[]): Promise<string> {
  return new Promise((resolve, reject) => {
    const child = spawn('git', args, {
      cwd: root,
      windowsHide: true,
      stdio: ['ignore', 'pipe', 'pipe'],
      shell: false,
    });

    let stdout = '';
    let stderr = '';

    child.stdout.setEncoding('utf8');
    child.stderr.setEncoding('utf8');

    child.stdout.on('data', (chunk: string) => {
      stdout += chunk;
    });

    child.stderr.on('data', (chunk: string) => {
      stderr += chunk;
    });

    child.once('error', reject);

    child.once('close', (code) => {
      if (code !== 0) {
        reject(new Error(stderr.trim() || `Git exited with code ${code}`));
        return;
      }

      resolve(stdout.trim());
    });
  });
}

async function readOptionalText(filePath: string): Promise<string | null> {
  try {
    const fileStats = await stat(filePath);

    if (!fileStats.isFile() || fileStats.size > MAX_DOCUMENT_BYTES) {
      return null;
    }

    return await readFile(filePath, 'utf8');
  } catch {
    return null;
  }
}

async function scanDirectory(
  root: string,
  current: string,
  results: ProjectFile[],
): Promise<void> {
  if (results.length >= MAX_FILES) return;

  const entries = await readdir(current, { withFileTypes: true });

  for (const entry of entries) {
    if (results.length >= MAX_FILES) return;
    if (entry.name.startsWith('.') && entry.name !== '.github') {
      if (IGNORED_DIRECTORIES.has(entry.name)) continue;
    }

    const fullPath = path.join(current, entry.name);
    const relativePath = path.relative(root, fullPath);

    if (SENSITIVE_NAMES.has(entry.name.toLowerCase())) continue;
    if (IGNORED_DIRECTORIES.has(entry.name)) continue;

    if (entry.isSymbolicLink()) continue;

    if (entry.isDirectory()) {
      results.push({
        path: relativePath,
        type: 'directory',
      });

      await scanDirectory(root, fullPath, results);
      continue;
    }

    if (entry.isFile()) {
      const fileStats = await stat(fullPath);

      results.push({
        path: relativePath,
        type: 'file',
        size: fileStats.size,
      });
    }
  }
}

export function createProjectInspector(projectRoot: string) {
  const root = path.resolve(projectRoot);

  async function inspect(): Promise<ProjectReport> {
    const warnings: string[] = [];
    const files: ProjectFile[] = [];

    const rootStats = await stat(root);

    if (!rootStats.isDirectory()) {
      throw new Error('Configured project root is not a directory.');
    }

    await scanDirectory(root, root, files);

    if (files.length >= MAX_FILES) {
      warnings.push(`File scan reached the ${MAX_FILES} file limit.`);
    }

    let branch = 'unknown';
    let changes: GitChange[] = [];
    let recentCommits: string[] = [];

    try {
      branch = await runGit(root, ['branch', '--show-current']);

      const status = await runGit(root, [
        'status',
        '--short',
        '--untracked-files=all',
      ]);

      changes = status
        ? status.split(/\r?\n/).map((line) => ({
            status: line.slice(0, 2).trim(),
            path: line.slice(3),
          }))
        : [];

      const log = await runGit(root, [
        'log',
        '-5',
        '--pretty=format:%h %s',
      ]);

      recentCommits = log ? log.split(/\r?\n/) : [];
    } catch {
      warnings.push('Git information could not be collected.');
    }

    const handoff = await readOptionalText(
      path.join(root, 'docs', 'AI_HANDOFF.md'),
    );

    const readme = await readOptionalText(
      path.join(root, 'README.md'),
    );

    let packageScripts: Record<string, string> = {};

    try {
      const packageContent = await readFile(
        path.join(root, 'package.json'),
        'utf8',
      );

      const packageJson = JSON.parse(packageContent) as {
        scripts?: Record<string, string>;
      };

      packageScripts = packageJson.scripts ?? {};
    } catch {
      warnings.push('Root package.json could not be read.');
    }

    return {
      root,
      scannedAt: new Date().toISOString(),
      files,
      git: {
        branch,
        changes,
        recentCommits,
      },
      documentation: {
        handoff,
        readme,
      },
      packageScripts,
      warnings,
    };
  }

  return { inspect };
}
