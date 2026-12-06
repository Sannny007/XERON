import { describe, expect, it } from 'vitest';
import { createWindowsActions, type WindowsAppId } from '../src/modules/windows/windows.actions.js';

describe('WindowsActions', () => {
  it('launches only fixed Windows application executables', async () => {
    const launched: string[] = [];
    const actions = createWindowsActions('win32', async (executable) => {
      launched.push(executable);
    });

    for (const app of ['calculator', 'notepad', 'explorer'] satisfies WindowsAppId[]) {
      await actions.openApp(app);
    }

    expect(launched).toEqual(['calc.exe', 'notepad.exe', 'explorer.exe']);
  });

  it('does not try to launch Windows apps on another platform', async () => {
    let launched = false;
    const actions = createWindowsActions('linux', async () => {
      launched = true;
    });

    await expect(actions.openApp('calculator')).rejects.toMatchObject({
      status: 501,
      code: 'WINDOWS_ONLY',
    });
    expect(launched).toBe(false);
  });
});
