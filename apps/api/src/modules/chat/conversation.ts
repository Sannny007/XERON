export interface ConversationTurn {
  role: "user" | "assistant";
  content: string;
}

function normalize(value: string): string {
  return value
    .normalize("NFKC")
    .toLowerCase()
    .replace(/[’‘]/g, "'")
    .replace(/\s+/g, " ")
    .trim();
}

function latestTurn(
  history: readonly ConversationTurn[],
  role: ConversationTurn["role"],
): string {
  for (let i = history.length - 1; i >= 0; i -= 1) {
    const turn = history[i];
    if (turn?.role === role) return turn.content;
  }

  return "";
}

function extractName(value: string): string | undefined {
  const patterns = [
    /\bmy name is\s+([a-z][a-z'-]{0,24})/i,
    /\bmera naam\s+([a-z][a-z'-]{0,24})/i,
    /मेरा नाम\s+([\p{L}]{1,25})/u,
  ];

  for (const pattern of patterns) {
    const match = pattern.exec(value);
    if (match?.[1]) return match[1].trim();
  }

  return undefined;
}

function findUserName(
  history: readonly ConversationTurn[],
): string | undefined {
  for (let i = history.length - 1; i >= 0; i -= 1) {
    const turn = history[i];

    if (turn?.role !== "user") continue;

    const name = extractName(turn.content);
    if (name) return name;
  }

  return undefined;
}

function isMatch(value: string, pattern: RegExp): boolean {
  return pattern.test(value);
}

export function buildConversationReply(
  message: string,
  history: readonly ConversationTurn[] = [],
): string {
  const text = normalize(message);
  const previousUser = latestTurn(history, "user");
  const previousAssistant = latestTurn(history, "assistant");
  const previousUserNormalized = normalize(previousUser);
  const name = findUserName(history);

  if (previousUserNormalized && previousAssistant) {
    return "Main tumhari baat samajhne ki koshish kar raha hoon. Is sawal ka abhi mere paas verified jawab nahi hai. Thoda aur context doge?";
  }

  return "Is sawal ka abhi mere paas verified jawab nahi hai. Mera general knowledge engine abhi development mein hai.";

  // Identity and conversation recall
  if (
    isMatch(
      text,
      /^(?:what is my name|mera naam kya hai|do you know my name|मेरा नाम क्या है)[?!. ]*$/iu,
    )
  ) {
    return name
      ? `Tumne mujhe apna naam ${name} bataya tha.`
      : "Abhi is conversation mein tumne apna naam nahi bataya hai.";
  }

  if (
    isMatch(
      text,
      /^(?:what did i tell you|maine kya kaha tha|maine abhi kya bola|what did i just say|मैंने क्या कहा था)[?!. ]*$/iu,
    )
  ) {
    return previousUser
      ? `Tumne kaha tha: "${previousUser}"`
      : "Abhi hamari conversation mein tumhara koi previous message nahi hai.";
  }

  if (
    isMatch(
      text,
      /^(?:what were we discussing|hum kya discuss kar rahe the|hum kis baare mein baat kar rahe the)[?!. ]*$/iu,
    )
  ) {
    return previousUser
      ? `Hum is baare mein baat kar rahe the: "${previousUser}"`
      : "Abhi conversation shuru hui hai. Tum kisi bhi topic se shuru kar sakte ho.";
  }

  // Name introduction
  const introducedName = extractName(message);

  if (introducedName) {
    return `Achha ${introducedName}, tumse baat karke achha laga. Batao, kya chal raha hai?`;
  }

  // Greetings
  if (
    isMatch(text, /^(?:hello|hi|hey|namaste|namaskar|नमस्ते|नमस्कार)[!. ]*$/iu)
  ) {
    return name
      ? `Hey ${name}! Main yahin hoon. Bolo, aaj kya baat karein?`
      : "Hey! Main yahin hoon. Bolo, kya chal raha hai?";
  }

  // Presence check
  if (
    isMatch(
      text,
      /^(?:are you there|you there|sun rahe ho|sun rahe ho kya|सुन रहे हो)[?!. ]*$/iu,
    )
  ) {
    return "Haan, main yahin hoon. Tumhari baat sun raha hoon.";
  }

  // Social conversation
  if (
    isMatch(text, /(?:how are you|kaise ho|kya haal hai|कैसे हो|क्या हाल है)/iu)
  ) {
    return "Main badhiya hoon aur tumse baat karne ke liye ready hoon. Tum kaise ho?";
  }

  // Emotional responses
  if (
    isMatch(
      text,
      /(?:i am sad|i feel sad|feeling low|i am upset|mood off|मैं उदास हूं|मैं उदास हूँ|मन उदास है|मेरा मूड खराब है)/iu,
    )
  ) {
    return "Ye sunkar achha nahi laga. Kya kuch hua hai? Agar tum batana chaho toh main sun raha hoon.";
  }

  if (
    isMatch(
      text,
      /(?:i am happy|feeling great|i am excited|good mood|मैं खुश हूं|मैं खुश हूँ|आज अच्छा लग रहा है)/iu,
    )
  ) {
    return "Are wah! Ye sunkar achha laga. Aaj kuch special hua hai?";
  }

  if (
    isMatch(
      text,
      /(?:i am angry|i am frustrated|very irritated|bahut gussa|मुझे गुस्सा आ रहा है)/iu,
    )
  ) {
    return "Samajh raha hoon. Kya hua? Aaram se batao, pehle poori baat samajhte hain.";
  }

  // Learning and work context
  if (
    isMatch(
      text,
      /(?:i am learning|i am studying|i work as|i am a developer|main seekh raha hoon|main padh raha hoon)/iu,
    )
  ) {
    return "Achha! Tum kis cheez par kaam ya padhai kar rahe ho? Main tumhare saath step-by-step discuss kar sakta hoon.";
  }

  // Capabilities
  if (
    isMatch(
      text,
      /(?:what can you do|your capabilities|tum kya kar sakte ho|what are your abilities)/iu,
    )
  ) {
    return "Main conversation kar sakta hoon, current session ki baatein yaad rakh sakta hoon aur XERON ke available tasks aur laptop features mein help kar sakta hoon. Meri general reasoning abhi development mein hai.";
  }

  // Follow-up handling
  if (
    isMatch(
      text,
      /^(?:aur batao|tell me more|continue|aage batao|फिर बताओ|और बताओ)[?!. ]*$/iu,
    )
  ) {
    return previousAssistant
      ? "Bilkul. Main apni pichhli baat ko aage badha sakta hoon. Kis part par aur detail chahiye?"
      : "Bilkul. Kis topic par baat aage badhayein?";
  }

  if (isMatch(text, /^(?:why|kyun|क्यों|how|kaise|कैसे)[?!. ]*$/iu)) {
    return previousUser
      ? `Tumhari pichhli baat "${previousUser}" ke baare mein pooch rahe ho? Thoda aur specific batao.`
      : "Kis cheez ke baare mein pooch rahe ho?";
  }

  if (
    isMatch(
      text,
      /^(?:yes|haan|ha|yeah|yep|no|nahi|nah|okay|ok|theek hai)[!. ]*$/iu,
    )
  ) {
    return previousAssistant
      ? "Theek hai. Main tumhari baat follow kar raha hoon. Aage bolo."
      : "Theek hai. Bolo, kya baat hai?";
  }

  // Farewell
  if (
    isMatch(
      text,
      /^(?:good night|gn|bye|goodbye|see you|शुभ रात्रि|अलविदा)[!. ]*$/iu,
    )
  ) {
    return "Theek hai. Jab bhi zaroorat ho, mujhe bula lena. Good night!";
  }

  // Context-aware fallback
  if (previousUserNormalized && previousAssistant) {
    return "Achha, main tumhari baat samajhne ki koshish kar raha hoon. Thoda aur batao, tumhara matlab kya hai?";
  }

  return "Main sun raha hoon. Apni baat thoda detail mein batao, taaki main tumhe sahi jawab de sakun.";
}
