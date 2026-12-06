import { mkdtemp, mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { afterEach, describe, expect, it } from 'vitest';
import { createWindowsFileActions } from '../src/modules/windows/windows.files.js';

let home: string | undefined;

afterEach(async () => {
  if (home) await rm(home, { recursive: true, force: true });
  home = undefined;
});

describe('WindowsFileActions', () => {
  it('creates and removes a file only after the caller opts in', async () => {
    home = await mkdtemp(path.join(os.tmpdir(), 'xeron-files-'));
    await mkdir(path.join(home, 'Documents'));
    const files = createWindowsFileActions({ platform: 'win32', homeDir: home });

    await files.createFile('Documents\\note.txt');
    expect(await readFile(path.join(home, 'Documents', 'note.txt'), 'utf8')).toBe('');
    await files.deleteFile('Documents\\note.txt');
    await expect(readFile(path.join(home, 'Documents', 'note.txt'))).rejects.toMatchObject({
      code: 'ENOENT',
    });
  });

  it('rejects absolute paths and traversal outside the user folder', async () => {
    home = await mkdtemp(path.join(os.tmpdir(), 'xeron-files-'));
    const files = createWindowsFileActions({ platform: 'win32', homeDir: home });

    await expect(files.createFile('..\\outside.txt')).rejects.toMatchObject({
      code: 'FILE_PATH_NOT_ALLOWED',
    });
    await expect(files.createFile('C:\\Windows\\win.ini')).rejects.toMatchObject({
      code: 'INVALID_FILE_PATH',
    });
  });

  it('will not delete a non-empty folder', async () => {
    home = await mkdtemp(path.join(os.tmpdir(), 'xeron-files-'));
    await mkdir(path.join(home, 'Documents'));
    await mkdir(path.join(home, 'Documents', 'keep'));
    await writeFile(path.join(home, 'Documents', 'keep', 'important.txt'), 'preserve');
    const files = createWindowsFileActions({ platform: 'win32', homeDir: home });

    await expect(files.deleteFolder('Documents\\keep')).rejects.toMatchObject({
      code: 'FOLDER_NOT_EMPTY',
    });
    expect(
      await readFile(path.join(home, 'Documents', 'keep', 'important.txt'), 'utf8'),
    ).toBe('preserve');
  });

  it('rejects file actions on non-Windows platforms', async () => {
    home = await mkdtemp(path.join(os.tmpdir(), 'xeron-files-'));
    const files = createWindowsFileActions({ platform: 'linux', homeDir: home });

    await expect(files.createFolder('Documents')).rejects.toMatchObject({
      code: 'WINDOWS_ONLY',
    });
  });
});
