import os from "node:os";
import type { ChatResponse, ChatChannel } from "@xeron/contracts";
import type { AuditLog } from "../audit/audit.js";
import { interpret, type Intent } from "../brain/interpret.js";
import type { TaskRepository } from "../tasks/task.repository.js";
import type { WindowsActions } from "../windows/windows.actions.js";
import type {
  WindowsFileOperation,
  WindowsFileActions,
} from "../windows/windows.files.js";
import type { MemoryRepository } from "../memory/memory.repository.js";
import {
  buildConversationReply,
  type ConversationTurn,
} from "./conversation.js";
import type { GeminiService } from "./gemini.service.js";

const PENDING_TTL_MS = 30_000;
const TITLE_MAX = 120;

interface PendingTaskDelete {
  kind: "delete_task";
  taskId: string;
  title: string;
  expiresAt: number;
}

interface PendingAppOpen {
  kind: "open_app";
  app: Extract<Intent, { type: "open_app" }>["app"];
  expiresAt: number;
}

interface PendingFileAction {
  kind: "file_action";
  operation: WindowsFileOperation;
  path: string;
  expiresAt: number;
}

interface PendingMemoryDelete {
  kind: "delete_memory";
  memoryId: string;
  content: string;
  expiresAt: number;
}

type PendingAction =
  | PendingTaskDelete
  | PendingAppOpen
  | PendingFileAction
  | PendingMemoryDelete;

interface Result {
  reply: string;
  refresh?: boolean;
}

export interface ChatServiceDeps {
  tasks: TaskRepository;
  audit: AuditLog;
  windows: WindowsActions;
  windowsFiles: WindowsFileActions;
  memories: MemoryRepository;
  now?: () => Date;
  gemini?: GeminiService;
}

function assertNever(value: never): never {
  throw new Error(`Unhandled intent: ${JSON.stringify(value)}`);
}

export class ChatService {
  private readonly pendingBySession = new Map<string, PendingAction>();
  private readonly now: () => Date;

  constructor(private readonly deps: ChatServiceDeps) {
    this.now = deps.now ?? (() => new Date());
  }

  async handle(
    message: string,
    sessionId = "default",
    history: readonly ConversationTurn[] = [],
    channel: ChatChannel = "text",
  ): Promise<Omit<ChatResponse, "sessionId">> {
    const intent = interpret(message);

    const isConfirmation =
      intent.type === "confirm_yes" || intent.type === "confirm_no";

    const pending = this.pendingBySession.get(sessionId);

    if (pending && this.now().getTime() > pending.expiresAt) {
      this.pendingBySession.delete(sessionId);
    }

    const currentPending = this.pendingBySession.get(sessionId);
    const cancelled = currentPending !== undefined && !isConfirmation;

    if (cancelled) {
      this.pendingBySession.delete(sessionId);
    }

    if (
      channel === "voice" &&
      intent.type === "confirm_yes" &&
      currentPending !== undefined
    ) {
      this.deps.audit.record("confirm_by_voice", "blocked");

      return {
        reply:
          "Sir, ye kaam awaaz se confirm nahi hoga. Keyboard ki confirm key dabaiye. Cancel karna ho to 'nahi' boliye.",
        intent: "confirm_requires_key",
        refresh: false,
      };
    }

    const result = await this.run(intent, sessionId, message, history);

    const prefix = cancelled
      ? "(Pichla pending action cancel kar diya.)\n"
      : "";

    return {
      reply: prefix + result.reply,
      intent: intent.type,
      refresh: result.refresh ?? false,
    };
  }

  private greeting(): string {
    const hour = this.now().getHours();

    if (hour < 12) return "Good morning";
    if (hour < 17) return "Good afternoon";

    return "Good evening";
  }

  private async run(
    intent: Intent,
    sessionId: string,
    message: string,
    history: readonly ConversationTurn[],
  ): Promise<Result> {
    const { tasks, audit } = this.deps;

    switch (intent.type) {
      case "greet":
        return {
          reply: `${this.greeting()} Sir! Main XERON hoon. 'help' likhiye, to batata hoon ki main abhi kya kar sakta hoon.`,
        };

      case "thanks":
        return { reply: "Koi baat nahi, Sir." };

      case "who":
        return {
          reply:
            "Main XERON hoon, aapka local-first personal assistant. Mera general knowledge engine abhi tayyar nahi hai.",
        };

      case "help":
        return {
          reply: [
            "Sir, abhi main ye kar sakta hoon:",
            "- time batao / date batao",
            "- system status (laptop ki RAM)",
            "- tasks dikhao",
            "- add task <naam> (jaise: add task dudh lana)",
            "- complete task <number>",
            "- delete task <number> (pehle aapse confirm karunga)",
            "- open calculator, notepad, or file explorer (confirmation required)",
            "- create file/folder <relative path> or delete file/folder <relative path> (confirmation required)",
            "File actions are limited to your user folder; only empty folders can be deleted.",
            "- remember that <fact>, what do you remember, forget memory <number>",
            "General knowledge ke open questions ka reliable jawab abhi available nahi hai.",
          ].join("\n"),
        };

      case "time":
        return {
          reply: `Sir, abhi ${this.now().toLocaleTimeString("en-IN", {
            hour: "2-digit",
            minute: "2-digit",
          })} baj rahe hain.`,
        };

      case "date":
        return {
          reply: `Sir, aaj ${this.now().toLocaleDateString("en-IN", {
            weekday: "long",
            day: "numeric",
            month: "long",
            year: "numeric",
          })} hai.`,
        };

      case "system_status": {
        const totalMB = Math.round(os.totalmem() / 1048576);
        const usedMB = totalMB - Math.round(os.freemem() / 1048576);
        const pct = Math.round((usedMB / totalMB) * 100);

        return {
          reply: `Sir, laptop ki RAM ${usedMB}/${totalMB} MB (${pct}%) use ho rahi hai. CPU threads: ${os.cpus().length}.`,
        };
      }

      case "list_tasks": {
        const list = tasks.list();

        if (list.length === 0) {
          return { reply: "Sir, abhi koi task nahi hai." };
        }

        const lines = list.map(
          (task, index) =>
            `${index + 1}. ${task.done ? "[done]" : "[ ]"} ${task.title}`,
        );

        return {
          reply: `Sir, aapke tasks:\n${lines.join("\n")}`,
        };
      }

      case "add_task": {
        const title = intent.title.trim();

        if (title.length < 1 || title.length > TITLE_MAX) {
          return {
            reply:
              "Sir, task ka naam 1 se 120 characters ka hona chahiye. Jaise: add task dudh lana",
          };
        }

        const task = tasks.create(title);

        audit.record("add_task", "ok");

        return {
          reply: `Theek hai Sir, task add kar diya: "${task.title}" (#${tasks.list().length})`,
          refresh: true,
        };
      }

      case "complete_task": {
        const task = tasks.list()[intent.number - 1];

        if (!task) {
          return {
            reply: `Sir, task #${intent.number} nahi mila. 'tasks dikhao' se list dekh lijiye.`,
          };
        }

        if (task.done) {
          return {
            reply: `Sir, task #${intent.number} pehle se done hai.`,
          };
        }

        tasks.update(task.id, { done: true });
        audit.record("complete_task", "ok");

        return {
          reply: `Shabash Sir! Task #${intent.number} done: "${task.title}"`,
          refresh: true,
        };
      }

      case "delete_task": {
        const task = tasks.list()[intent.number - 1];

        if (!task) {
          return {
            reply: `Sir, task #${intent.number} nahi mila.`,
          };
        }

        this.pendingBySession.set(sessionId, {
          kind: "delete_task",
          taskId: task.id,
          title: task.title,
          expiresAt: this.now().getTime() + PENDING_TTL_MS,
        });

        return {
          reply: `Sir, task #${intent.number} "${task.title}" delete karna hai? Ye wapas nahi aayega. 'haan' ya 'nahi' likhiye (30 second mein).`,
        };
      }

      case "open_app": {
        const label = intent.app === "explorer" ? "File Explorer" : intent.app;

        this.pendingBySession.set(sessionId, {
          kind: "open_app",
          app: intent.app,
          expiresAt: this.now().getTime() + PENDING_TTL_MS,
        });

        return {
          reply: `${label} open karna hai? 30 seconds ke andar 'haan' ya 'nahi' boliye.`,
        };
      }

      case "file_action": {
        this.pendingBySession.set(sessionId, {
          kind: "file_action",
          operation: intent.operation,
          path: intent.path,
          expiresAt: this.now().getTime() + PENDING_TTL_MS,
        });

        const actionText = intent.operation.startsWith("create_")
          ? "create"
          : "delete";

        const itemType = intent.operation.endsWith("_folder")
          ? "folder"
          : "file";

        return {
          reply: `Aapke user folder mein "${intent.path}" ${itemType} ${actionText} karna hai? 30 seconds mein 'haan' ya 'nahi' boliye.`,
        };
      }

      case "remember": {
        const memory = this.deps.memories.create(intent.content);

        audit.record("create_memory", "ok");

        return {
          reply: `Theek hai, yaad rakhunga: "${memory.content}"`,
          refresh: true,
        };
      }

      case "list_memories": {
        const memories = this.deps.memories.list();

        if (memories.length === 0) {
          return {
            reply:
              'Abhi koi saved memory nahi hai. Save karne ke liye "remember that ..." kahiye.',
          };
        }

        return {
          reply: `Aapki saved memories:\n${memories
            .map((memory, index) => `${index + 1}. ${memory.content}`)
            .join("\n")}`,
        };
      }

      case "forget_memory": {
        const memory = this.deps.memories.list()[intent.number - 1];

        if (!memory) {
          return {
            reply: `Memory #${intent.number} nahi mili.`,
          };
        }

        this.pendingBySession.set(sessionId, {
          kind: "delete_memory",
          memoryId: memory.id,
          content: memory.content,
          expiresAt: this.now().getTime() + PENDING_TTL_MS,
        });

        return {
          reply: `Saved memory "${memory.content}" delete karni hai? 30 seconds mein 'haan' ya 'nahi' boliye.`,
        };
      }

      case "confirm_yes": {
        const action = this.pendingBySession.get(sessionId);

        if (!action) {
          return {
            reply: "Sir, abhi confirm karne ke liye kuch pending nahi hai.",
          };
        }

        this.pendingBySession.delete(sessionId);

        if (action.kind === "open_app") {
          try {
            await this.deps.windows.openApp(action.app);
          } catch (error) {
            this.deps.audit.record("open_app", "failed");
            throw error;
          }

          this.deps.audit.record("open_app", "ok");

          const label =
            action.app === "explorer" ? "File Explorer" : action.app;

          return {
            reply: `${label} open kar diya.`,
          };
        }

        if (action.kind === "delete_memory") {
          const removed = this.deps.memories.remove(action.memoryId);

          audit.record("delete_memory", removed ? "ok" : "not_found");

          return {
            reply: removed
              ? `Memory delete kar di: "${action.content}".`
              : "Ye memory pehle hi delete ho chuki hai.",
            refresh: true,
          };
        }

        if (action.kind === "file_action") {
          const methods: Record<
            WindowsFileOperation,
            (relativePath: string) => Promise<void>
          > = {
            create_file: (relativePath) =>
              this.deps.windowsFiles.createFile(relativePath),

            create_folder: (relativePath) =>
              this.deps.windowsFiles.createFolder(relativePath),

            delete_file: (relativePath) =>
              this.deps.windowsFiles.deleteFile(relativePath),

            delete_folder: (relativePath) =>
              this.deps.windowsFiles.deleteFolder(relativePath),
          };

          try {
            await methods[action.operation](action.path);
          } catch (error) {
            this.deps.audit.record(action.operation, "failed");
            throw error;
          }

          this.deps.audit.record(action.operation, "ok");

          return {
            reply: `"${action.path}" par ${action.operation.replace("_", " ")} complete.`,
          };
        }

        const removed = tasks.remove(action.taskId);

        audit.record("delete_task", removed ? "ok" : "not_found");

        return {
          reply: removed
            ? `Delete kar diya: "${action.title}".`
            : "Sir, wo task pehle hi hata hua tha.",
          refresh: true,
        };
      }

      case "confirm_no": {
        const had = this.pendingBySession.has(sessionId);

        this.pendingBySession.delete(sessionId);

        return {
          reply: had
            ? "Theek hai Sir, cancel kar diya."
            : "Sir, kuch pending nahi tha.",
        };
      }

      case "too_long":
        return {
          reply:
            "Sir, message thoda bada hai. Chhota karke bhejiye (300 characters tak).",
        };

      case "unknown":
        if (this.deps.gemini) {
          try {
            return {
              reply: await this.deps.gemini.reply(message, history),
            };
          } catch {
            return {
              reply:
                "Sir, AI service abhi available nahi hai. Please try again.",
            };
          }
        }

        return {
          reply: buildConversationReply(message, history),
        };

      default:
        return assertNever(intent);
    }
  }
}
