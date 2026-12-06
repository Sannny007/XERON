import { spawn } from 'node:child_process';
import { AppError } from '../../errors.js';

export const WINDOWS_APP_IDS = ['calculator', 'notepad', 'explorer'] as const;
export type WindowsAppId = (typeof WINDOWS_APP_IDS)[number];

const EXECUTABLES: Record<WindowsAppId, string> = {
  calculator: 'calc.exe',
  notepad: 'notepad.exe',
  explorer: 'explorer.exe',
};

export interface WindowsActions {
  openApp(app: WindowsAppId): Promise<void>;
}

function launchExecutable(executable: string): Promise<void> {
  return new Promise((resolve, reject) => {
    const child = spawn(executable, [], {
      detached: true,
      windowsHide: true,
      stdio: 'ignore',
    });
    child.once('error', reject);
    child.once('spawn', () => {
      child.unref();
      resolve();
    });
  });
}

export function createWindowsActions(
  platform = process.platform,
  launch: (executable: string) => Promise<void> = launchExecutable,
): WindowsActions {
  return {
    async openApp(app) {
      if (platform !== 'win32') {
        throw new AppError(501, 'WINDOWS_ONLY', 'Windows app launching is only available on Windows.');
      }
      await launch(EXECUTABLES[app]);
    },
  };
}
