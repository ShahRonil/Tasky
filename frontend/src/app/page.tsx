"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  CoveyQuadrant,
  DailyBrief,
  Task,
  fetchDailyBrief,
  intakeTasks,
  updateTask,
  checkBackendHealth,
} from "@/lib/api";
import {
  CompletedHistory,
  FixedSchedule,
  ProgressHorizon,
  QuadrantBox,
  useDissolve,
} from "@/components/CoveyMatrix";
import { VoiceOverlay } from "@/components/VoiceOverlay";
import { ThemeToggle } from "@/components/ThemeToggle";
import { useDesktopVoiceBridge, useVoiceHotkey, isDesktopApp } from "@/hooks/useVoiceHotkey";

const DEMO_USER_ID = "demo-user-001";

const QUADRANTS: { key: CoveyQuadrant; title: string; subtitle: string; accent: string }[] = [
  { key: "Q1_URGENT_IMPORTANT", title: "Do first", subtitle: "Urgent & important", accent: "#c96a5a" },
  { key: "Q2_IMPORTANT_NOT_URGENT", title: "Plan ahead", subtitle: "Important, not urgent", accent: "#7d9b76" },
  { key: "Q3_URGENT_NOT_IMPORTANT", title: "Quick wins", subtitle: "Urgent, less important", accent: "#d4a05a" },
  { key: "Q4_NOT_URGENT_NOT_IMPORTANT", title: "Let go", subtitle: "Neither urgent nor important", accent: "#a89b8c" },
];

export default function Dashboard() {
  const [brief, setBrief] = useState<DailyBrief | null>(null);
  const [voiceOpen, setVoiceOpen] = useState(false);
  const [ambientState, setAmbientState] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [backendOnline, setBackendOnline] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const intakeRef = useRef<HTMLTextAreaElement>(null);

  const openVoice = useCallback(() => setVoiceOpen(true), []);

  useVoiceHotkey(openVoice);
  useDesktopVoiceBridge(openVoice);

  useEffect(() => {
    checkBackendHealth().then(setBackendOnline);
  }, []);

  const loadBrief = useCallback(async () => {
    try {
      const data = await fetchDailyBrief(DEMO_USER_ID);
      setBrief(data);
    } catch {
      setBrief({
        quadrants: {
          Q1_URGENT_IMPORTANT: [],
          Q2_IMPORTANT_NOT_URGENT: [],
          Q3_URGENT_NOT_IMPORTANT: [],
          Q4_NOT_URGENT_NOT_IMPORTANT: [],
        },
        fixed_schedule: [],
        completed_history: [],
        progress_percent: 0,
        total_tasks: 0,
        completed_tasks: 0,
      });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadBrief();
  }, [loadBrief]);

  const handleMoveTask = async (taskId: number, from: CoveyQuadrant, to: CoveyQuadrant) => {
    setBrief((prev) => {
      if (!prev) return prev;
      const quadrants = { ...prev.quadrants };
      let moved: Task | undefined;
      quadrants[from] = quadrants[from].filter((t) => {
        if (t.id === taskId) moved = t;
        return t.id !== taskId;
      });
      if (moved) {
        quadrants[to] = [...quadrants[to], { ...moved, quadrant: to }];
      }
      return { ...prev, quadrants };
    });
    try {
      await updateTask(taskId, DEMO_USER_ID, { quadrant: to });
    } catch {
      await loadBrief();
    }
  };

  const removeFromQuadrant = useCallback((taskId: number, completedTask?: Task) => {
    setBrief((prev) => {
      if (!prev) return prev;
      const quadrants = { ...prev.quadrants };
      let removed: Task | undefined = completedTask;
      for (const key of Object.keys(quadrants) as CoveyQuadrant[]) {
        const found = quadrants[key].find((t) => t.id === taskId);
        if (found) removed = found;
        quadrants[key] = quadrants[key].filter((t) => t.id !== taskId);
      }
      const historyItem = removed
        ? { ...removed, is_completed: true }
        : null;
      const completed_history = historyItem
        ? [historyItem, ...prev.completed_history.filter((t) => t.id !== taskId)]
        : prev.completed_history;
      const completed_tasks = prev.completed_tasks + 1;
      const total_tasks = prev.total_tasks;
      return {
        ...prev,
        quadrants,
        completed_history,
        completed_tasks,
        progress_percent:
          total_tasks > 0 ? Math.round((completed_tasks / total_tasks) * 1000) / 10 : 0,
      };
    });
  }, []);

  const { dissolvingIds, dissolve } = useDissolve(removeFromQuadrant);

  const handleComplete = async (taskId: number) => {
    let taskSnapshot: Task | undefined;
    setBrief((prev) => {
      if (!prev) return prev;
      for (const key of Object.keys(prev.quadrants) as CoveyQuadrant[]) {
        const found = prev.quadrants[key].find((t) => t.id === taskId);
        if (found) taskSnapshot = found;
      }
      return prev;
    });
    await updateTask(taskId, DEMO_USER_ID, { is_completed: true });
    dissolve(taskId, taskSnapshot);
  };

  const handleTranscript = async (text: string) => {
    setAmbientState("processing");
    setError(null);
    setInfo(null);
    try {
      const result = await intakeTasks(text, DEMO_USER_ID, "demo@local.dev");
      await loadBrief();
      setBackendOnline(true);
      const n = result.tasks.length;
      if (result.source === "local") {
        setInfo(`Sorted ${n} task${n === 1 ? "" : "s"} offline — Gemini quota is resting.`);
      } else {
        setInfo(`Sorted ${n} task${n === 1 ? "" : "s"} into your matrix.`);
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Request failed";
      setError(msg.includes("Cannot reach") ? msg : `Couldn't sort tasks: ${msg}`);
      if (msg.includes("Cannot reach")) setBackendOnline(false);
    } finally {
      setTimeout(() => setAmbientState(null), 2000);
    }
  };

  if (loading) {
    return <div className="loading-screen">Getting your day ready…</div>;
  }

  const greeting = (() => {
    const h = new Date().getHours();
    if (h < 12) return "Good morning";
    if (h < 17) return "Good afternoon";
    return "Good evening";
  })();

  return (
    <main className={`dashboard ${ambientState ? "ambient-pulse" : ""}`}>
      <header className="dashboard-header">
        <div>
          <h1>Tasky</h1>
          <p className="subtitle">
            {greeting} — let&apos;s make today feel manageable.
            {isDesktopApp() && <span className="desktop-badge"> · running in background</span>}
          </p>
        </div>
        <div className="header-actions">
          <ThemeToggle />
          <button className="voice-trigger" onClick={() => setVoiceOpen(true)}>
            🎙 Talk to Tasky
          </button>
        </div>
      </header>

      <ProgressHorizon percent={brief?.progress_percent ?? 0} />

      {!backendOnline && (
        <div className="backend-banner">
          Backend offline — run{" "}
          <code>cd backend &amp;&amp; uvicorn app.main:app --reload --port 8000</code>
        </div>
      )}
      {error && <div className="error-banner">{error}</div>}
      {info && <div className="info-banner">{info}</div>}

      <div className="dashboard-grid">
        <section className="matrix-section">
          <div className="quadrant-grid">
            {QUADRANTS.map((q) => (
              <QuadrantBox
                key={q.key}
                quadrantKey={q.key}
                title={q.title}
                subtitle={q.subtitle}
                accent={q.accent}
                tasks={brief?.quadrants[q.key] ?? []}
                onComplete={handleComplete}
                onMoveTask={handleMoveTask}
                dissolvingIds={dissolvingIds}
              />
            ))}
          </div>
        </section>

        <aside className="sidebar">
          <FixedSchedule tasks={brief?.fixed_schedule ?? []} />

          <CompletedHistory tasks={brief?.completed_history ?? []} />

          <div className="intake-panel">
            <h3>Brain dump</h3>
            <p className="intake-hint-top">Paste everything at once — one per line, or separated by commas.</p>
            <textarea
              ref={intakeRef}
              id="text-intake"
              placeholder={"Team meeting tomorrow at 2pm\nPay electricity bill Friday\nSubmit lab report\nCall dentist"}
              rows={6}
              onKeyDown={async (e) => {
                if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                  e.preventDefault();
                  const val = intakeRef.current?.value.trim();
                  if (val) {
                    await handleTranscript(val);
                    if (intakeRef.current) intakeRef.current.value = "";
                  }
                }
              }}
            />
            <button
              type="button"
              className="intake-submit"
              onClick={async () => {
                const val = intakeRef.current?.value.trim();
                if (val) {
                  await handleTranscript(val);
                  if (intakeRef.current) intakeRef.current.value = "";
                }
              }}
            >
              Sort all tasks
            </button>
            <p className="hint">Ctrl+Enter also works</p>
          </div>
        </aside>
      </div>

      <VoiceOverlay
        open={voiceOpen}
        onClose={() => setVoiceOpen(false)}
        onTranscript={handleTranscript}
      />
    </main>
  );
}
