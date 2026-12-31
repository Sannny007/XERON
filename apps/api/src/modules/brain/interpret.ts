import type { WindowsAppId } from '../windows/windows.actions.js';
import type { WindowsFileOperation } from '../windows/windows.files.js';

export const MAX_MESSAGE_LENGTH = 300;

export type Intent =
  | { type: 'greet' }
  | { type: 'thanks' }
  | { type: 'who' }
  | { type: 'help' }
  | { type: 'time' }
  | { type: 'date' }
  | { type: 'system_status' }
  | { type: 'list_tasks' }
  | { type: 'add_task'; title: string }
  | { type: 'complete_task'; number: number }
  | { type: 'delete_task'; number: number }
  | { type: 'open_app'; app: WindowsAppId }
  | { type: 'file_action'; operation: WindowsFileOperation; path: string }
  | { type: 'remember'; content: string }
  | { type: 'list_memories' }
  | { type: 'forget_memory'; number: number }
  | { type: 'confirm_yes' }
  | { type: 'confirm_no' }
  | { type: 'too_long' }
  | { type: 'unknown' };

const YES = /^(?:haan|han|ha|yes|y|ok|okay|confirm|kar do|हाँ|हां|जी हाँ|जी हां|ठीक है|कर दो)[.! ]*$/iu;
const NO = /^(?:nahi|nahin|na|no|n|cancel|ruko|mat karo|नहीं|नही|ना|रद्द करो|मत करो)[.! ]*$/iu;

const ADD_PATTERNS: RegExp[] = [
  /^(?:add|jodo|naya|new)\s+(?:a\s+)?(?:task|kaam)\b\s*(?:karo|kar do)?\s*[:\-]?\s*(.*)$/i,
  /^(?:task|kaam)\s+(?:add|jodo|banao)\b\s*(?:karo|kar do)?\s*[:\-]?\s*(.*)$/i,
  /^(?:काम|टास्क)\s+(?:जोड़ो|जोड़ें|ऐड करो)\s*[:\-]?\s*(.*)$/u,
  /^(?:नया|नई)\s+(?:काम|टास्क)\s*[:\-]?\s*(.*)$/u,
];

const COMPLETE_PATTERNS: RegExp[] = [
  /^(?:complete|done|finish|khatam)\s+(?:task\s+)?#?(\d{1,4})$/i,
  /^task\s+#?(\d{1,4})\s+(?:done|complete|ho gaya|khatam)$/i,
  /^(?:टास्क|काम|कार्य)\s+#?(\d{1,4})\s+(?:पूरा|पूर्ण)(?:\s+करो)?$/u,
  /^(?:टास्क|काम|कार्य)\s+#?(\d{1,4})\s+(?:हो गया|निपट गया)$/u,
];

const DELETE_PATTERNS: RegExp[] = [
  /^(?:delete|remove|hatao|mitao)\s+(?:task\s+)?#?(\d{1,4})$/i,
  /^task\s+#?(\d{1,4})\s+(?:delete|remove|hatao|mitao)$/i,
  /^(?:टास्क|काम|कार्य)\s+#?(\d{1,4})\s+(?:हटाओ|मिटाओ|डिलीट करो)$/u,
  /^(?:हटाओ|मिटाओ|डिलीट करो)\s+(?:टास्क|काम|कार्य)\s+#?(\d{1,4})$/u,
];

const APP_ALIASES: Record<string, WindowsAppId> = {
  calculator: 'calculator',
  calc: 'calculator',
  'कैलकुलेटर': 'calculator',
  'कैल्कुलेटर': 'calculator',
  notepad: 'notepad',
  'नोटपैड': 'notepad',
  'text editor': 'notepad',
  explorer: 'explorer',
  'file explorer': 'explorer',
  'फाइल एक्सप्लोरर': 'explorer',
  'फ़ाइल एक्सप्लोरर': 'explorer',
};

function parseFileAction(text: string): Intent | undefined {
  const match =
    /^(create|make|banao|delete|remove|बनाओ|बनाएं|हटाओ|मिटाओ)\s+(file|folder|directory|फ़ाइल|फाइल|फ़ोल्डर|फोल्डर)\s+(?:"([^"]+)"|([^"].+))$/iu.exec(text);
  if (!match) return undefined;

  const verb = (match[1] ?? '').toLowerCase();
  const targetType = (match[2] ?? '').toLowerCase();
  const targetPath = (match[3] ?? match[4] ?? '').trim();
  if (!targetPath || targetPath.length > 240) return undefined;

  const deleting = ['delete', 'remove', 'हटाओ', 'मिटाओ'].includes(verb);
  const isFolder = ['folder', 'directory', 'फ़ोल्डर', 'फोल्डर'].includes(targetType);
  const operation: WindowsFileOperation = deleting
    ? isFolder ? 'delete_folder' : 'delete_file'
    : isFolder ? 'create_folder' : 'create_file';
  return { type: 'file_action', operation, path: targetPath };
}

function parseMemoryCommand(text: string): Intent | undefined {
  const remember = /^(?:remember(?: that)?|yaad rakhna(?: ki)?|yaad rakho(?: ki)?|याद रखो(?: कि)?|याद रखना(?: कि)?)\s*[:,-]?\s*(.{1,240})$/iu.exec(text);
  if (remember) {
    const content = remember[1]?.trim();
    return content ? { type: 'remember', content } : undefined;
  }
  if (/^(?:what do you remember|tumhe kya yaad hai|meri memories|memories dikhao|तुम्हें क्या याद है|तुम्हे क्या याद है|मेरी यादें|यादें दिखाओ)[?!. ]*$/iu.test(text)) {
    return { type: 'list_memories' };
  }
  const forget = /^(?:forget|bhool jao|delete)\s+memory\s+#?(\d{1,4})$|^(?:भूल जाओ|याद मिटाओ)\s+#?(\d{1,4})$/iu.exec(text);
  if (forget) {
    const number = forget[1] ?? forget[2];
    return { type: 'forget_memory', number: Number.parseInt(number ?? '0', 10) };
  }
  return undefined;
}

function firstMatch(patterns: RegExp[], text: string): RegExpExecArray | null {
  for (const pattern of patterns) {
    const match = pattern.exec(text);
    if (match) return match;
  }
  return null;
}

export function interpret(input: string): Intent {
  const text = input.trim().replace(/\s+/g, ' ');
  if (text.length === 0) return { type: 'unknown' };
  if (text.length > MAX_MESSAGE_LENGTH) return { type: 'too_long' };

  if (YES.test(text)) return { type: 'confirm_yes' };
  if (NO.test(text)) return { type: 'confirm_no' };

  const add = firstMatch(ADD_PATTERNS, text);
  if (add) return { type: 'add_task', title: (add[1] ?? '').trim() };

  const complete = firstMatch(COMPLETE_PATTERNS, text);
  if (complete) return { type: 'complete_task', number: Number.parseInt(complete[1] ?? '0', 10) };

  const del = firstMatch(DELETE_PATTERNS, text);
  if (del) return { type: 'delete_task', number: Number.parseInt(del[1] ?? '0', 10) };

  const openApp =
    /^(?:open|launch|start|kholo|खोलो|खोलिए)\s+(?:(?:the|a)\s+)?(calculator|calc|notepad|text editor|file explorer|explorer|कैलकुलेटर|कैल्कुलेटर|नोटपैड|फाइल एक्सप्लोरर|फ़ाइल एक्सप्लोरर)(?:\.exe)?$/iu.exec(text);
  const hindiOpenApp =
    /^(कैलकुलेटर|कैल्कुलेटर|नोटपैड|फाइल एक्सप्लोरर|फ़ाइल एक्सप्लोरर)\s+(?:खोलो|खोलिए)$/u.exec(text);
  if (openApp || hindiOpenApp) {
    const app = APP_ALIASES[(openApp?.[1] ?? hindiOpenApp?.[1] ?? '').toLowerCase()];
    if (app) return { type: 'open_app', app };
  }

  const fileAction = parseFileAction(text);
  if (fileAction) return fileAction;

  const memoryCommand = parseMemoryCommand(text);
  if (memoryCommand) return memoryCommand;

  if (/^(?:(?:tu|tum) (?:hai )?(?:kaun|kon)(?: (?:hai|he|ho))?|(?:kaun|kon) (?:hai|he) tu)(?: bhai)?[?!. ]*$/i.test(text)) {
    return { type: 'who' };
  }
  if (/^(?:meri )?list (?:dikhao|dikha|padho|batao|kholo)[?!. ]*$/i.test(text)) {
    return { type: 'list_tasks' };
  }
  if (/\b(?:shut ?down|restart)\b/i.test(text)) {
    return { type: 'unknown' };
  }
  if (/\bkitna baja\b/i.test(text)) {
    return { type: 'time' };
  }

  if (
    /\b(?:tum kaun|aap kaun|who are you|apna naam|tumhara naam|naam kya)\b/i.test(text) ||
    /(?:तुम कौन|आप कौन|तुम्हारा नाम|आपका नाम|नाम क्या)/u.test(text)
  ) {
    return { type: 'who' };
  }
  if (
    /\b(?:help|madad|commands|kya kar sakte|kya kar sakta)\b/i.test(text) ||
    /(?:मदद|क्या कर सकते|तुम क्या कर सकते|आप क्या कर सकते|आदेश)/u.test(text)
  ) {
    return { type: 'help' };
  }

  const mentionsTask =
    /\b(?:tasks?|kaam)\b/i.test(text) || /(?:टास्क|काम|कार्य)/u.test(text);
  const asksList =
    /\b(?:dikhao|batao|list|show|pending|kya|konsa|kaun se|my|mere)\b/i.test(text) ||
    /(?:दिखाओ|बताओ|सूची|लंबित|क्या|कौन से|मेरे)/u.test(text);
  if (
    mentionsTask &&
    (asksList || /^(?:tasks?|kaam|टास्क|काम|कार्य)$/iu.test(text))
  ) {
    return { type: 'list_tasks' };
  }

  if (
    /\b(?:time|samay|baje|waqt)\b/i.test(text) ||
    /(?:समय|वक्त|बजे)/u.test(text)
  ) {
    return { type: 'time' };
  }
  if (
    /\b(?:date|tarikh|tareekh|din)\b/i.test(text) ||
    /(?:तारीख|तारीख़|दिनांक|दिन)/u.test(text)
  ) {
    return { type: 'date' };
  }
  if (
    /\b(?:ram|memory|status|system|cpu|laptop)\b/i.test(text) ||
    /(?:रैम|मेमोरी|स्थिति|सिस्टम|सीपीयू|लैपटॉप)/u.test(text)
  ) {
    return { type: 'system_status' };
  }
  if (
    /\b(?:thanks|thank you|thx|shukriya|dhanyavad)\b/i.test(text) ||
    /(?:शुक्रिया|धन्यवाद)/u.test(text)
  ) {
    return { type: 'thanks' };
  }

  if (
    /^(?:hi|hello|hey|namaste|namaskar|salaam|good (?:morning|afternoon|evening)|नमस्ते|नमस्कार|सलाम)(?:\s+xeron)?[.! ]*$/iu.test(text) ||
    /^(?:xeron|ज़ेरॉन|जेरॉन)[.! ]*$/iu.test(text)
  ) {
    return { type: 'greet' };
  }

  return { type: 'unknown' };
}