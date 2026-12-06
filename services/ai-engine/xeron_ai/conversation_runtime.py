from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import re


@dataclass
class ConversationRuntime:
    name: str = "Sir"
    history_limit: int = 12
    history: list[dict[str, str]] = field(default_factory=list)
    user_name: str | None = None
    last_topic: str | None = None
    turn_count: int = 0

    def _remember(self, role: str, text: str) -> None:
        self.history.append({
            "role": role,
            "text": text.strip(),
            "time": datetime.now().isoformat(timespec="seconds"),
        })
        self.history = self.history[-self.history_limit:]

    def _clean(self, text: str) -> str:
        return re.sub(r"\s+", " ", text.strip().lower())

    def _reply(self, text: str) -> str:
        msg = self._clean(text)

        if not msg:
            return "Sir, aapki awaaz clear nahi aayi. Ek baar phir boliye."

        if re.search(r"\b(hello|hi|hey|namaste|namaskar)\b|नमस्ते", msg):
            return "Namaste Sir. Main sun raha hoon. Aaj kya chal raha hai?"

        if re.search(r"\b(who are you|tum kaun|kaun ho|your name)\b", msg):
            return "Sir, main XERON hoon. Aapka personal assistant. Abhi main aapse conversation kar raha hoon."

        if re.search(r"\b(how are you|kaise ho|kaisa hai)\b", msg):
            return "Main ready hoon Sir. Aap bataiye, aap kaise hain?"

        if re.search(r"\b(thank you|thanks|shukriya|dhanyawad)\b", msg):
            return "You're welcome Sir. Main yahin hoon."

        if re.search(r"\b(bye|goodbye|see you|band ho jao)\b", msg):
            return "Theek hai Sir. Jab zaroorat ho, mujhe bula lijiye."

        name_match = re.search(
            r"(?:my name is|mera naam|mujhe)\s+([a-zA-Z][a-zA-Z ]{1,30})",
            msg,
        )
        if name_match and ("naam" in msg or "my name" in msg):
            self.user_name = name_match.group(1).strip().title()
            return f"Milkar achha laga, {self.user_name} Sir."

        if re.search(r"\b(what did i say|maine kya kaha|pichhli baat)\b", msg):
            previous = [
                item["text"] for item in self.history[:-1]
                if item["role"] == "user"
            ]
            if previous:
                return f"Sir, aapne pehle kaha tha: {previous[-1]}"
            return "Sir, abhi hamari conversation mein koi previous baat nahi hai."

        if re.search(r"\b(continue|aage bolo|phir batao|aur batao)\b", msg):
            if self.last_topic:
                return f"Sir, hum {self.last_topic} ke baare mein baat kar rahe the. Aap kis part se continue karna chahenge?"
            return "Bilkul Sir. Aap bataiye kis topic par continue karein?"

        if re.search(r"\b(xeron|project|coding|code|error|bug)\b", msg):
            self.last_topic = "XERON development"
            return "Samajh gaya Sir. XERON development par baat karte hain. Aap abhi kis problem ya feature par kaam kar rahe hain?"

        if re.search(r"\b(tired|thak gaya|thak gaye|bored|pareshan)\b", msg):
            return "Samajh raha hoon Sir. Thoda break lena chahein, ya mujhse baat karke mind halka karna chahenge?"

        if msg.endswith("?") or re.search(
            r"\b(why|how|what|when|where|kaise|kyun|kya|kab|kahan)\b",
            msg,
        ):
            return "Sir, aapka sawaal samajhne ki koshish kar raha hoon. Thoda context aur batayein, taaki main galat jawab na doon."

        if len(msg.split()) <= 3:
            return "Ji Sir, main sun raha hoon. Thoda aur bataiye."

        return "Samajh gaya Sir. Main aapki baat follow kar raha hoon. Iske baare mein thoda aur batayein."

    def respond(self, text: str) -> str:
        self.turn_count += 1
        self._remember("user", text)

        response = self._reply(text)

        self._remember("assistant", response)
        return response

    def reset(self) -> None:
        self.history.clear()
        self.last_topic = None
        self.turn_count = 0


_runtime = ConversationRuntime()


def respond(text: str) -> str:
    """Persistent process-level conversational fallback."""
    return _runtime.respond(text)


def reset_conversation() -> None:
    _runtime.reset()
