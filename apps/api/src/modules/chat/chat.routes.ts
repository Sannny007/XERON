import express, {
  type NextFunction,
  type Request,
  type Response,
} from "express";

import { ChatRequestSchema } from "@xeron/contracts";
import { AppError } from "../../errors.js";

import type { ChatService } from "./chat.service.js";
import type { ChatSessionRepository } from "./session.repository.js";
import { createChatSessionRouter } from "./session.routes.js";

export function createChatRouter(
  chat: ChatService,
  sessions: ChatSessionRepository,
): express.Router {
  const router = express.Router();
  let defaultSessionId: string | undefined;

  router.use("/sessions", createChatSessionRouter(sessions));

  router.post("/", (req: Request, res: Response, next: NextFunction) => {
    const parsed = ChatRequestSchema.safeParse(req.body);

    if (!parsed.success) {
      next(
        new AppError(
          400,
          "VALIDATION_ERROR",
          'Send { "message": "text", "sessionId": "optional UUID" }.',
        ),
      );
      return;
    }

    let sessionId = parsed.data.sessionId;

    if (!sessionId) {
      if (!defaultSessionId || !sessions.get(defaultSessionId)) {
        defaultSessionId = sessions.create().id;
      }

      sessionId = defaultSessionId;
    }

    const session = sessions.get(sessionId);

    if (!session) {
      next(new AppError(404, "NOT_FOUND", "Chat session not found."));
      return;
    }

      void chat
      .handle(
        parsed.data.message,
        sessionId,
        session.messages,
        parsed.data.channel ?? "text",
      )
      .then((response) => {
        sessions.appendTurn(sessionId, parsed.data.message, response.reply);

        res.json({
          ...response,
          sessionId,
        });
      })
      .catch(next);
  });

  return router;
}
