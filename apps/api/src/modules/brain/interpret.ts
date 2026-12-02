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
  | { type: 'confirm_yes' }
  | { type: 'confirm_no' }
  | { type: 'too_long' }
  | { type: 'unknown' };

const YES = /^(?:haan|han|ha|yes|y|ok|okay|confirm|kar do)[.! ]*$/i;
const NO = /^(?:nahi|nahin|na|no|n|cancel|ruko|mat karo)[.! ]*$/i;

const ADD_PATTERNS: RegExp[] = [
  /^(?:add|jodo|naya|new)\s+(?:a\s+)?(?:task|kaam)\b\s*(?:karo|kar do)?\s*[:\-]?\s*(.*)$/i,
  /^(?:task|kaam)\s+(?:add|jodo|banao)\b\s*(?:karo|kar do)?\s*[:\-]?\s*(.*)$/i,
];

const COMPLETE_PATTERNS: RegExp[] = [
  /^(?:complete|done|finish|khatam)\s+(?:task\s+)?#?(\d{1,4})$/i,
  /^task\s+#?(\d{1,4})\s+(?:done|complete|ho gaya|khatam)$/i,
];

const DELETE_PATTERNS: RegExp[] = [
  /^(?:delete|remove|hatao|mitao)\s+(?:task\s+)?#?(\d{1,4})$/i,
  /^task\s+#?(\d{1,4})\s+(?:delete|remove|hatao|mitao)$/i,
];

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

  if (/\b(?:tum kaun|aap kaun|who are you|apna naam|tumhara naam|naam kya)\b/i.test(text)) {
    return { type: 'who' };
  }
  if (/\b(?:help|madad|commands|kya kar sakte|kya kar sakta)\b/i.test(text)) {
    return { type: 'help' };
  }

  const mentionsTask = /\b(?:tasks?|kaam)\b/i.test(text);
  const asksList = /\b(?:dikhao|batao|list|show|pending|kya|konsa|kaun se|my|mere)\b/i.test(text);
  if (mentionsTask && (asksList || /^(?:tasks?|kaam)$/i.test(text))) {
    return { type: 'list_tasks' };
  }

  if (/\b(?:time|samay|baje|waqt)\b/i.test(text)) return { type: 'time' };
  if (/\b(?:date|tarikh|tareekh|din)\b/i.test(text)) return { type: 'date' };
  if (/\b(?:ram|memory|status|system|cpu|laptop)\b/i.test(text)) return { type: 'system_status' };
  if (/\b(?:thanks|thank you|thx|shukriya|dhanyavad)\b/i.test(text)) return { type: 'thanks' };

  if (
    /^(?:hi|hello|hey|namaste|namaskar|salaam|good (?:morning|afternoon|evening))(?:\s+xeron)?[.! ]*$/i.test(text) ||
    /^xeron[.! ]*$/i.test(text)
  ) {
    return { type: 'greet' };
  }

  return { type: 'unknown' };
}