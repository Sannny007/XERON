import os from 'node:os';
import type { ChatResponse } from '@xeron/contracts';
import type { AuditLog } from '../audit/audit.js';
import { interpret, type Intent } from '../brain/interpret.js';
import type { TaskRepository } from '../tasks/task.repository.js';

const PENDING_TTL_MS = 30_000;
const TITLE_MAX = 120;

interface PendingDelete {
  taskId: string;
  title: string;
  expiresAt: number;
}

interface Result {
  reply: string;
  refresh?: boolean;
}

export interface ChatServiceDeps {
  tasks: TaskRepository;
  audit: AuditLog;
  now?: () => Date;
}

function assertNever(value: never): never {
  throw new Error(`Unhandled intent: ${JSON.stringify(value)}`);
}

export class ChatService {
  
  private pending: PendingDelete | null = null;
  private readonly now: () => Date;

  constructor(private readonly deps: ChatServiceDeps) {
    this.now = deps.now ?? (() => new Date());
  }

  handle(message: string): ChatResponse {
    const intent = interpret(message);
    const isConfirmation = intent.type === 'confirm_yes' || intent.type === 'confirm_no';

    
    if (this.pending && this.now().getTime() > this.pending.expiresAt) this.pending = null;
    const cancelled = this.pending !== null && !isConfirmation;
    if (cancelled) this.pending = null;

    const result = this.run(intent);
    const prefix = cancelled ? '(Pichla pending action cancel kar diya.)\n' : '';
    return { reply: prefix + result.reply, intent: intent.type, refresh: result.refresh ?? false };
  }

  private greeting(): string {
    const hour = this.now().getHours();
    if (hour < 12) return 'Good morning';
    if (hour < 17) return 'Good afternoon';
    return 'Good evening';
  }

  private run(intent: Intent): Result {
    const { tasks, audit } = this.deps;

    switch (intent.type) {
      case 'greet':
        return {
          reply: `${this.greeting()} Sir! Main XERON hoon. 'help' likhiye, to batata hoon ki main abhi kya kar sakta hoon.`,
        };

      case 'thanks':
        return { reply: 'Koi baat nahi, Sir.' };

      case 'who':
        return {
          reply:
            'Main XERON hoon, aapka personal AI companion project. Abhi main ek rule-based (deterministic) brain par chal raha hoon. Custom neural model abhi Planned hai, aur main uska dikhawa nahi karunga.',
        };

      case 'help':
        return {
          reply: [
            'Sir, abhi main ye kar sakta hoon:',
            '- time batao / date batao',
            '- system status (laptop ki RAM)',
            '- tasks dikhao',
            '- add task <naam>   (jaise: add task dudh lana)',
            '- complete task <number>',
            '- delete task <number>   (pehle aapse confirm karunga)',
            'Baaki sab abhi Planned hai.',
          ].join('\n'),
        };

      case 'time':
        return {
          reply: `Sir, abhi ${this.now().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })} baj rahe hain.`,
        };

      case 'date':
        return {
          reply: `Sir, aaj ${this.now().toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })} hai.`,
        };

      case 'system_status': {
        const totalMB = Math.round(os.totalmem() / 1048576);
        const usedMB = totalMB - Math.round(os.freemem() / 1048576);
        const pct = Math.round((usedMB / totalMB) * 100);
        return {
          reply: `Sir, laptop ki RAM ${usedMB}/${totalMB} MB (${pct}%) use ho rahi hai. CPU threads: ${os.cpus().length}.`,
        };
      }

      case 'list_tasks': {
        const list = tasks.list();
        if (list.length === 0) return { reply: 'Sir, abhi koi task nahi hai.' };
        const lines = list.map((t, i) => `${i + 1}. ${t.done ? '[done]' : '[ ]'} ${t.title}`);
        return { reply: `Sir, aapke tasks:\n${lines.join('\n')}` };
      }

      case 'add_task': {
        const title = intent.title.trim();
        if (title.length < 1 || title.length > TITLE_MAX) {
          return { reply: 'Sir, task ka naam 1 se 120 characters ka hona chahiye. Jaise: add task dudh lana' };
        }
        const task = tasks.create(title);
        audit.record('add_task', 'ok');
        return {
          reply: `Theek hai Sir, task add kar diya: "${task.title}" (#${tasks.list().length})`,
          refresh: true,
        };
      }

      case 'complete_task': {
        const task = tasks.list()[intent.number - 1];
        if (!task) return { reply: `Sir, task #${intent.number} nahi mila. 'tasks dikhao' se list dekh lijiye.` };
        if (task.done) return { reply: `Sir, task #${intent.number} pehle se done hai.` };
        tasks.update(task.id, { done: true });
        audit.record('complete_task', 'ok');
        return { reply: `Shabash Sir! Task #${intent.number} done: "${task.title}"`, refresh: true };
      }

      
      case 'delete_task': {
        const task = tasks.list()[intent.number - 1];
        if (!task) return { reply: `Sir, task #${intent.number} nahi mila.` };
        this.pending = {
          taskId: task.id,
          title: task.title,
          expiresAt: this.now().getTime() + PENDING_TTL_MS,
        };
        return {
          reply: `Sir, task #${intent.number} "${task.title}" delete karna hai? Ye wapas nahi aayega. 'haan' ya 'nahi' likhiye (30 second mein).`,
        };
      }

      case 'confirm_yes': {
        const action = this.pending;
        if (!action) return { reply: 'Sir, abhi confirm karne ke liye kuch pending nahi hai.' };
        this.pending = null;
        const removed = tasks.remove(action.taskId);
        audit.record('delete_task', removed ? 'ok' : 'not_found');
        return {
          reply: removed ? `Delete kar diya: "${action.title}".` : 'Sir, wo task pehle hi hata hua tha.',
          refresh: true,
        };
      }

      case 'confirm_no': {
        const had = this.pending !== null;
        this.pending = null;
        return { reply: had ? 'Theek hai Sir, cancel kar diya.' : 'Sir, kuch pending nahi tha.' };
      }

      case 'too_long':
        return { reply: 'Sir, message thoda bada hai. Chhota karke bhejiye (300 characters tak).' };

      case 'unknown':
        return {
          reply:
            "Sir, ye mujhe abhi samajh nahi aaya. Main abhi rule-based hoon, neural model Planned hai. 'help' likhiye.",
        };

      default:
        return assertNever(intent);
    }
  }
}