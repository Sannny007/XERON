'use client';

import { useCallback, useEffect, useState } from 'react';

// TEMPORARY placeholder (ADR-0007, ADR-0008): uses the voices of the operating system.
// Those are pretrained models we did not build. Only local voices are used (never online
// ones) and speaking is OFF by default. XERON's own voice engine will replace this hook.

const KEY = 'xeron.voice';

function cleanForSpeech(text: string): string {
  return text.replace(/\[ \]|\[done\]/g, '').replace(/^- /gm, '').replace(/"/g, '');
}

export function useVoice() {
  const [supported, setSupported] = useState(false);
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [hidden, setHidden] = useState(0);
  const [enabled, setEnabled] = useState(false);
  const [voiceUri, setVoiceUri] = useState('');

  useEffect(() => {
    if (!('speechSynthesis' in window)) return;
    setSupported(true);
    try {
      const saved = JSON.parse(localStorage.getItem(KEY) ?? '{}') as { on?: boolean; voice?: string };
      setEnabled(saved.on === true);
      if (saved.voice) setVoiceUri(saved.voice);
    } catch {
      // Storage can be unavailable; defaults stay.
    }

    const load = () => {
      const all = window.speechSynthesis.getVoices();
      const local = all.filter((v) => v.localService);
      setVoices(local);
      setHidden(all.length - local.length);
      setVoiceUri(
        (current) =>
          current ||
          local.find((v) => v.lang === 'en-IN')?.voiceURI ||
          local.find((v) => v.lang.startsWith('en'))?.voiceURI ||
          local[0]?.voiceURI ||
          '',
      );
    };
    load();
    window.speechSynthesis.addEventListener('voiceschanged', load);
    return () => {
      window.speechSynthesis.removeEventListener('voiceschanged', load);
      window.speechSynthesis.cancel();
    };
  }, []);

  const save = (on: boolean, voice: string) => {
    try {
      localStorage.setItem(KEY, JSON.stringify({ on, voice }));
    } catch {
      // ignore
    }
  };

  const stop = useCallback(() => {
    if (supported) window.speechSynthesis.cancel();
  }, [supported]);

  const speakNow = useCallback(
    (text: string) => {
      const voice = voices.find((v) => v.voiceURI === voiceUri);
      if (!supported || !voice) return;
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(cleanForSpeech(text));
      utterance.voice = voice;
      utterance.lang = voice.lang;
      window.speechSynthesis.speak(utterance);
    },
    [supported, voices, voiceUri],
  );

  const speak = useCallback(
    (text: string) => {
      if (enabled) speakNow(text);
    },
    [enabled, speakNow],
  );

  const toggle = (on: boolean) => {
    setEnabled(on);
    save(on, voiceUri);
    if (!on) stop();
  };

  const choose = (uri: string) => {
    setVoiceUri(uri);
    save(enabled, uri);
  };

  return { supported, voices, hidden, enabled, voiceUri, toggle, choose, speak, speakNow, stop };
}

export type VoiceState = ReturnType<typeof useVoice>;