"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AudioRingVisualizer } from "./AudioRingVisualizer";
import { WS_URL } from "@/lib/api";

interface VoiceOverlayProps {
  open: boolean;
  onClose: () => void;
  onTranscript: (text: string) => void;
}

export function VoiceOverlay({ open, onClose, onTranscript }: VoiceOverlayProps) {
  const [state, setState] = useState<"idle" | "listening" | "thinking" | "speaking">("idle");
  const [transcript, setTranscript] = useState("");
  const wsRef = useRef<WebSocket | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const mediaRef = useRef<MediaStream | null>(null);

  const startCapture = useCallback(async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaRef.current = stream;

      const audioCtx = new AudioContext();
      const source = audioCtx.createMediaStreamSource(stream);
      const analyser = audioCtx.createAnalyser();
      analyser.fftSize = 256;
      source.connect(analyser);
      analyserRef.current = analyser;

      const ws = new WebSocket(`${WS_URL}/ws/live`);
      wsRef.current = ws;

      ws.onopen = () => setState("listening");
      ws.onmessage = (evt) => {
        const data = JSON.parse(evt.data);
        if (data.type === "status") setState(data.state);
        if (data.type === "tasks_extracted") {
          setState("speaking");
          onTranscript(transcript);
        }
      };

      const recognition = ("webkitSpeechRecognition" in window || "SpeechRecognition" in window)
        ? new ((window as unknown as { webkitSpeechRecognition: new () => SpeechRecognition }).webkitSpeechRecognition ||
            (window as unknown as { SpeechRecognition: new () => SpeechRecognition }).SpeechRecognition)()
        : null;

      if (recognition) {
        recognition.continuous = true;
        recognition.interimResults = true;
        recognition.onresult = (event: SpeechRecognitionEvent) => {
          let text = "";
          for (let i = 0; i < event.results.length; i++) {
            text += event.results[i][0].transcript;
          }
          setTranscript(text);
        };
        recognition.start();
      }
    } catch {
      setState("idle");
    }
  }, [onTranscript, transcript]);

  const stopCapture = useCallback(() => {
    wsRef.current?.close();
    mediaRef.current?.getTracks().forEach((t) => t.stop());
    wsRef.current = null;
    mediaRef.current = null;
    analyserRef.current = null;
    setState("idle");
  }, []);

  useEffect(() => {
    if (open) {
      startCapture();
    } else {
      stopCapture();
      setTranscript("");
    }
    return stopCapture;
  }, [open, startCapture, stopCapture]);

  if (!open) return null;

  return (
    <div className="voice-overlay" onClick={onClose}>
      <div className="voice-panel" onClick={(e) => e.stopPropagation()}>
        <p className="voice-panel-title">I&apos;m listening</p>
        <p className="voice-panel-sub">Tell me what&apos;s on your plate — I&apos;ll sort it out.</p>
        <AudioRingVisualizer state={state} analyser={analyserRef.current} size={140} />
        <p className="voice-state">{state === "idle" ? "ready" : state}</p>
        {transcript && <p className="voice-transcript">&ldquo;{transcript}&rdquo;</p>}
        <button
          className="voice-submit"
          onClick={() => {
            if (transcript.trim()) {
              setState("thinking");
              wsRef.current?.send(JSON.stringify({ type: "transcript", text: transcript }));
              onTranscript(transcript);
              onClose();
            }
          }}
        >
          Sort my tasks
        </button>
        <button className="voice-close" onClick={onClose}>
          Not now
        </button>
      </div>
    </div>
  );
}
