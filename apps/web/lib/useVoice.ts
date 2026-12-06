'use client';

import { useCallback, useEffect, useState } from 'react';
import { api } from './api';

// TEMPORARY placeholder (ADR-0007, ADR-0008): uses the voices of the operating system.
// Those are pretrained models we did not build. Only local voices are used (never online
// ones) and speaking is OFF by default. XERON's own voice engine will replace this hook.

const KEY = 'xeron.voice';

function cleanForSpeech(text: string): string {
  return text.replace(/\[ \]|\[done\]/g, '').replace(/^- /gm, '').replace(/"/g, '');
}

function splitSpeech(text: string): string[] {
  const chunks: string[] = [];
  let remaining = text;
  while (remaining.length > 500) {
    let splitAt = remaining.lastIndexOf(' ', 500);
    if (splitAt < 1) splitAt = 500;
    chunks.push(remaining.slice(0, splitAt).trim());
    remaining = remaining.slice(splitAt).trim();
  }
  if (remaining) chunks.push(remaining);
  return chunks;
}

export function useVoice() {
  const [supported, setSupported] = useState(false);
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [hidden, setHidden] = useState(0);
  const [enabled, setEnabled] = useState(false);
  const [voiceUri, setVoiceUri] = useState('');
  const [speechError, setSpeechError] = useState('');
  const [speaking, setSpeaking] = useState(false);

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
          local.find((v) => v.lang === 'hi-IN')?.voiceURI ||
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
    setSpeaking(false);
    void api.stopSpeaking().catch((error: unknown) => {
      setSpeechError(error instanceof Error ? error.message : 'Could not stop local speech.');
    });
  }, [supported]);

  const speakNow = useCallback(
    (text: string) => {
      const voice = voices.find((v) => v.voiceURI === voiceUri);
      const speechText = cleanForSpeech(text).trim();
      if (!speechText) return;
      setSpeechError('');
      if (supported && voice) {
        window.speechSynthesis.cancel();
        const utterance = new SpeechSynthesisUtterance(speechText);
        utterance.voice = voice;
        utterance.lang = voice.lang;
        utterance.onstart = () => setSpeaking(true);
        utterance.onend = () => setSpeaking(false);
        utterance.onerror = () => {
          setSpeaking(false);
          setSpeechError('Browser speech playback failed.');
        };
        window.speechSynthesis.speak(utterance);
        return;
      }
      setSpeaking(true);
      void (async () => {
        try {
          for (const chunk of splitSpeech(speechText)) {
            await api.speak(chunk);
          }
        } finally {
          setSpeaking(false);
        }
      })().catch((error: unknown) => {
        setSpeechError(error instanceof Error ? error.message : 'Local speech playback failed.');
      });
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

  return {
    supported,
    voices,
    hidden,
    enabled,
    voiceUri,
    speechError,
    speaking,
    toggle,
    choose,
    speak,
    speakNow,
    stop,
  };
}

export type VoiceState = ReturnType<typeof useVoice>;