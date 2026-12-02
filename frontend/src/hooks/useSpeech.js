import { useCallback, useEffect, useRef, useState } from 'react';

export function useSpeech(onTranscript) {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const speechRecognitionSupported = Boolean(SpeechRecognition);
  const speechSynthesisSupported = 'speechSynthesis' in window;

  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [micError, setMicError] = useState('');
  const recognitionRef = useRef(null);
  const onTranscriptRef = useRef(onTranscript);

  useEffect(() => {
    onTranscriptRef.current = onTranscript;
  }, [onTranscript]);

  useEffect(() => {
    if (!SpeechRecognition) return;
    const rec = new SpeechRecognition();
    rec.lang = 'en-IN';
    rec.interimResults = false;
    rec.maxAlternatives = 1;

    rec.onresult = (event) => {
      const text = event.results?.[0]?.[0]?.transcript || '';
      setListening(false);
      if (text && onTranscriptRef.current) {
        onTranscriptRef.current(text);
      }
    };
    rec.onerror = (e) => {
      setListening(false);
      if (e?.error === 'not-allowed' || e?.error === 'service-not-allowed') {
        setMicError('Microphone permission denied. Allow mic access in browser or use typed fallback below.');
      } else if (e?.error && e.error !== 'no-speech' && e.error !== 'aborted') {
        setMicError(`Speech recognition error: ${e.error}`);
      }
    };
    rec.onend = () => setListening(false);
    recognitionRef.current = rec;

    return () => {
      try {
        rec.stop();
      } catch {
        // ignore
      }
    };
  }, [SpeechRecognition]);

  const startListening = useCallback(() => {
    if (!recognitionRef.current) return;
    setMicError('');
    if (speechSynthesisSupported) {
      window.speechSynthesis.cancel();
      setSpeaking(false);
    }
    try {
      setListening(true);
      recognitionRef.current.start();
    } catch {
      setListening(false);
    }
  }, [speechSynthesisSupported]);

  const stopListening = useCallback(() => {
    if (!recognitionRef.current) return;
    try {
      recognitionRef.current.stop();
    } catch {
      // ignore
    }
    setListening(false);
  }, []);

  const speak = useCallback(
    (text, onFinished) => {
      if (!speechSynthesisSupported || !text) {
        if (onFinished) onFinished();
        return;
      }
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = 'en-IN';
      utterance.rate = 1.02;
      utterance.onstart = () => setSpeaking(true);
      utterance.onend = () => {
        setSpeaking(false);
        if (onFinished) onFinished();
      };
      utterance.onerror = () => {
        setSpeaking(false);
        if (onFinished) onFinished();
      };
      window.speechSynthesis.speak(utterance);
    },
    [speechSynthesisSupported]
  );

  const stopSpeaking = useCallback(() => {
    if (!speechSynthesisSupported) return;
    window.speechSynthesis.cancel();
    setSpeaking(false);
  }, [speechSynthesisSupported]);

  return {
    speechRecognitionSupported,
    speechSynthesisSupported,
    listening,
    speaking,
    micError,
    startListening,
    stopListening,
    speak,
    stopSpeaking,
  };
}
