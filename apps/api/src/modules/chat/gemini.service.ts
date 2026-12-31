import type { ConversationTurn } from "./conversation.js";

interface GeminiResponse {
  candidates?: {
    content?: {
      parts?: { text?: string; thought?: boolean }[];
    };
  }[];
}

export class GeminiService {
  constructor(
    private readonly apiKey: string,
    private readonly model = "gemini-3.5-flash-lite",
  ) {}

  async reply(
    message: string,
    history: readonly ConversationTurn[] = [],
  ): Promise<string> {
    if (!this.apiKey) {
      throw new Error("Gemini API key is missing.");
    }

    const contents = [
      ...history.slice(-12).map((turn) => ({
        role: turn.role === "assistant" ? "model" : "user",
        parts: [{ text: turn.content }],
      })),
      {
        role: "user",
        parts: [{ text: message }],
      },
    ];

    const response = await fetch(
      `https://generativelanguage.googleapis.com/v1beta/models/${this.model}:generateContent`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "x-goog-api-key": this.apiKey,
        },
        signal: AbortSignal.timeout(30000),
        body: JSON.stringify({
          systemInstruction: {
            parts: [{
              text: [
                "You are XERON, a personal AI assistant.",
                "Speak naturally in Hindi, English or Hinglish.",
                "Be clear, helpful and concise.",
                "Never claim to execute actions yourself.",
                "Do not invent access to files or devices.",
              ].join(" "),
            }],
          },
          contents,
        }),
      },
    );

    if (!response.ok) {
      throw new Error(`Gemini request failed (${response.status}).`);
    }

    const data = (await response.json()) as GeminiResponse;

    const reply = data.candidates?.[0]?.content?.parts
      ?.filter((part) => !part.thought)
      .map((part) => part.text ?? "")
      .join("")
      .trim();

    if (!reply) {
      throw new Error("Gemini returned an empty response.");
    }

    return reply;
  }
}