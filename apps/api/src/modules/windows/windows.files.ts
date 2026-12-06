import { lstat, mkdir, open, realpath, rmdir, unlink } from 'node:fs/promises';
import path from 'node:path';
import { AppError } from '../../errors.js';

export type WindowsFileOperation = 'create_file' | 'create_folder' | 'delete_file' | 'delete_folder';

export interface WindowsFileActions {
  createFile(relativePath: string): Promise<void>;
  createFolder(relativePath: string): Promise<void>;
  deleteFile(relativePath: string): Promise<void>;
  deleteFolder(relativePath: string): Promise<void>;
}

interface WindowsFileOptions {
  platform?: string;
  homeDir?: string;
}

function isWithin(parent: string, candidate: string): boolean {
  const relative = path.relative(parent, candidate);
  return relative !== '' && relative !== '..' && !relative.startsWith(`..${path.sep}`) && !path.isAbsolute(relative);
}

export function createWindowsFileActions(options: WindowsFileOptions = {}): WindowsFileActions {
  const platform = options.platform ?? process.platform;
  const homeDir = options.homeDir ?? process.env.USERPROFILE ?? process.env.HOME ?? '';

  async function resolveTarget(relativePath: string): Promise<string> {
    if (platform !== 'win32') {
      throw new AppError(501, 'WINDOWS_ONLY', 'File actions are only available on Windows.');
    }
    if (
      !homeDir ||
      !relativePath.trim() ||
      relativePath.includes('\0') ||
      relativePath.includes(':') ||
      path.isAbsolute(relativePath)
    ) {
      throw new AppError(400, 'INVALID_FILE_PATH', 'Use a relative path inside your Windows user folder.');
    }

    const root = await realpath(homeDir);
    const target = path.resolve(root, relativePath);
    if (!isWithin(root, target)) {
      throw new AppError(403, 'FILE_PATH_NOT_ALLOWED', 'File actions are limited to your Windows user folder.');
    }

    let parent: string;
    try {
      parent = await realpath(path.dirname(target));
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code === 'ENOENT') {
        throw new AppError(404, 'PARENT_FOLDER_NOT_FOUND', 'The parent folder does not exist.');
      }
      throw error;
    }
    if (parent !== root && !isWithin(root, parent)) {
      throw new AppError(403, 'FILE_PATH_NOT_ALLOWED', 'The parent folder resolves outside your Windows user folder.');
    }
    return path.join(parent, path.basename(target));
  }

  async function create(relativePath: string, kind: 'file' | 'folder'): Promise<void> {
    const target = await resolveTarget(relativePath);
    try {
      await lstat(target);
      throw new AppError(409, 'FILE_ALREADY_EXISTS', 'That file or folder already exists.');
    } catch (error) {
      if (error instanceof AppError) throw error;
      if ((error as NodeJS.ErrnoException).code !== 'ENOENT') throw error;
    }

    if (kind === 'folder') {
      await mkdir(target);
      return;
    }
    const file = await open(target, 'wx');
    await file.close();
  }

  async function remove(relativePath: string, kind: 'file' | 'folder'): Promise<void> {
    const target = await resolveTarget(relativePath);
    let stats;
    try {
      stats = await lstat(target);
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code === 'ENOENT') {
        throw new AppError(404, 'FILE_NOT_FOUND', 'That file or folder does not exist.');
      }
      throw error;
    }
    if (stats.isSymbolicLink() || (kind === 'file' ? !stats.isFile() : !stats.isDirectory())) {
      throw new AppError(400, 'FILE_TYPE_MISMATCH', `The requested path is not a regular ${kind}.`);
    }
    if (kind === 'folder') {
      try {
        await rmdir(target);
      } catch (error) {
        if ((error as NodeJS.ErrnoException).code === 'ENOTEMPTY') {
          throw new AppError(409, 'FOLDER_NOT_EMPTY', 'Only empty folders can be deleted.');
        }
        throw error;
      }
      return;
    }
    await unlink(target);
  }

  return {
    createFile: (relativePath) => create(relativePath, 'file'),
    createFolder: (relativePath) => create(relativePath, 'folder'),
    deleteFile: (relativePath) => remove(relativePath, 'file'),
    deleteFolder: (relativePath) => remove(relativePath, 'folder'),
  };
}
