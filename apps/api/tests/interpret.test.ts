import { describe, expect, it } from 'vitest';
import { interpret, MAX_MESSAGE_LENGTH, type Intent } from '../src/modules/brain/interpret.js';

const cases: Array<[string, Intent]> = [
  ['hello', { type: 'greet' }],
  ['Hi XERON!', { type: 'greet' }],
  ['namaste', { type: 'greet' }],
  ['नमस्ते', { type: 'greet' }],
  ['time kya hai', { type: 'time' }],
  ['kitne baje hain', { type: 'time' }],
  ['समय बताओ', { type: 'time' }],
  ['aaj ki date batao', { type: 'date' }],
  ['आज की तारीख बताओ', { type: 'date' }],
  ['ram kitni use ho rahi hai', { type: 'system_status' }],
  ['लैपटॉप की रैम', { type: 'system_status' }],
  ['system status', { type: 'system_status' }],
  ['tasks dikhao', { type: 'list_tasks' }],
  ['mere kaam batao', { type: 'list_tasks' }],
  ['मेरे काम दिखाओ', { type: 'list_tasks' }],
  ['tasks', { type: 'list_tasks' }],
  ['add task Write README', { type: 'add_task', title: 'Write README' }],
  ['task add karo: dudh lana', { type: 'add_task', title: 'dudh lana' }],
  ['naya kaam gym jana', { type: 'add_task', title: 'gym jana' }],
  ['काम जोड़ो दूध लाना', { type: 'add_task', title: 'दूध लाना' }],
  ['add task', { type: 'add_task', title: '' }],
  ['complete task 2', { type: 'complete_task', number: 2 }],
  ['task 3 ho gaya', { type: 'complete_task', number: 3 }],
  ['टास्क 2 पूरा करो', { type: 'complete_task', number: 2 }],
  ['delete task 1', { type: 'delete_task', number: 1 }],
  ['hatao 2', { type: 'delete_task', number: 2 }],
  ['हटाओ कार्य 3', { type: 'delete_task', number: 3 }],
  ['open calculator', { type: 'open_app', app: 'calculator' }],
  ['कैलकुलेटर खोलो', { type: 'open_app', app: 'calculator' }],
  ['launch notepad', { type: 'open_app', app: 'notepad' }],
  ['नोटपैड खोलो', { type: 'open_app', app: 'notepad' }],
  ['open file explorer', { type: 'open_app', app: 'explorer' }],
  ['create file "Documents\\note.txt"', {
    type: 'file_action',
    operation: 'create_file',
    path: 'Documents\\note.txt',
  }],
  ['create folder "Documents\\XERON"', {
    type: 'file_action',
    operation: 'create_folder',
    path: 'Documents\\XERON',
  }],
  ['delete file "Documents\\note.txt"', {
    type: 'file_action',
    operation: 'delete_file',
    path: 'Documents\\note.txt',
  }],
  ['remember that I prefer Hinglish', {
    type: 'remember',
    content: 'I prefer Hinglish',
  }],
  ['याद रखो कि मुझे हिंदी पसंद है', {
    type: 'remember',
    content: 'मुझे हिंदी पसंद है',
  }],
  ['what do you remember?', { type: 'list_memories' }],
  ['तुम्हें क्या याद है?', { type: 'list_memories' }],
  ['forget memory 2', { type: 'forget_memory', number: 2 }],
  ['भूल जाओ 2', { type: 'forget_memory', number: 2 }],
  ['haan', { type: 'confirm_yes' }],
  ['हाँ', { type: 'confirm_yes' }],
  ['nahi', { type: 'confirm_no' }],
  ['नहीं', { type: 'confirm_no' }],
  ['help', { type: 'help' }],
  ['मदद करो', { type: 'help' }],
  ['tum kaun ho', { type: 'who' }],
  ['आप कौन हैं', { type: 'who' }],
  ['thanks', { type: 'thanks' }],
  ['धन्यवाद', { type: 'thanks' }],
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

  it('does not accept arbitrary executable names as app commands', () => {
    expect(interpret('open powershell').type).toBe('unknown');
  });

  it('does not parse empty file action paths', () => {
    expect(interpret('create file ""').type).toBe('unknown');
  });
});