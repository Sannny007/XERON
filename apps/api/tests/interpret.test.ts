import { describe, expect, it } from 'vitest';
import { interpret, MAX_MESSAGE_LENGTH, type Intent } from '../src/modules/brain/interpret.js';

const cases: Array<[string, Intent]> = [
  ['hello', { type: 'greet' }],
  ['Hi XERON!', { type: 'greet' }],
  ['namaste', { type: 'greet' }],
  ['time kya hai', { type: 'time' }],
  ['kitne baje hain', { type: 'time' }],
  ['aaj ki date batao', { type: 'date' }],
  ['ram kitni use ho rahi hai', { type: 'system_status' }],
  ['system status', { type: 'system_status' }],
  ['tasks dikhao', { type: 'list_tasks' }],
  ['mere kaam batao', { type: 'list_tasks' }],
  ['tasks', { type: 'list_tasks' }],
  ['add task Write README', { type: 'add_task', title: 'Write README' }],
  ['task add karo: dudh lana', { type: 'add_task', title: 'dudh lana' }],
  ['naya kaam gym jana', { type: 'add_task', title: 'gym jana' }],
  ['add task', { type: 'add_task', title: '' }],
  ['complete task 2', { type: 'complete_task', number: 2 }],
  ['task 3 ho gaya', { type: 'complete_task', number: 3 }],
  ['delete task 1', { type: 'delete_task', number: 1 }],
  ['hatao 2', { type: 'delete_task', number: 2 }],
  ['haan', { type: 'confirm_yes' }],
  ['nahi', { type: 'confirm_no' }],
  ['help', { type: 'help' }],
  ['tum kaun ho', { type: 'who' }],
  ['thanks', { type: 'thanks' }],
];

describe('interpret', () => {
  it.each(cases)('"%s"', (input, expected) => {
    expect(interpret(input)).toEqual(expected);
  });

  it('treats empty and blank input as unknown', () => {
    expect(interpret('')).toEqual({ type: 'unknown' });
    expect(interpret('   ')).toEqual({ type: 'unknown' });
  });

  it('rejects very long input before matching', () => {
    expect(interpret('a'.repeat(MAX_MESSAGE_LENGTH + 1))).toEqual({ type: 'too_long' });
  });

  it('does not treat a sentence that merely contains a command as a command', () => {
    expect(interpret('delete task 1; DROP TABLE tasks').type).toBe('unknown');
  });

  it('does not read "add taskforce" as "add task"', () => {
    expect(interpret('add taskforce meeting').type).not.toBe('add_task');
  });
});