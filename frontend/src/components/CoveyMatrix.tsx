"use client";

import { useState, type DragEvent } from "react";
import type { CoveyQuadrant, Task } from "@/lib/api";

const DRAG_MIME = "application/x-tasky-task";

interface TaskCardProps {
  task: Task;
  fromQuadrant: CoveyQuadrant;
  onComplete: (id: number) => void;
  dissolving?: boolean;
}

export function TaskCard({ task, fromQuadrant, onComplete, dissolving }: TaskCardProps) {
  return (
    <div
      className={`task-card ${dissolving ? "dissolving" : ""} ${task.is_completed ? "completed" : ""}`}
      draggable={!dissolving && !task.is_completed}
      onDragStart={(e) => {
        e.dataTransfer.setData(DRAG_MIME, JSON.stringify({ taskId: task.id, fromQuadrant }));
        e.dataTransfer.effectAllowed = "move";
        e.currentTarget.classList.add("dragging");
      }}
      onDragEnd={(e) => e.currentTarget.classList.remove("dragging")}
    >
      <label className="task-check" onClick={(e) => e.stopPropagation()}>
        <input
          type="checkbox"
          checked={task.is_completed}
          onChange={() => onComplete(task.id)}
          disabled={dissolving}
        />
        <span className="task-title">{task.title}</span>
      </label>
      {task.description && <p className="task-desc">{task.description}</p>}
      <div className="task-meta">
        <span className="task-type">{task.type.replace("_", " ")}</span>
        {task.due_date && <span className="task-due">{new Date(task.due_date).toLocaleString()}</span>}
      </div>
    </div>
  );
}

interface QuadrantBoxProps {
  quadrantKey: CoveyQuadrant;
  title: string;
  subtitle: string;
  tasks: Task[];
  accent: string;
  onComplete: (id: number) => void;
  onMoveTask: (taskId: number, from: CoveyQuadrant, to: CoveyQuadrant) => void;
  dissolvingIds: Set<number>;
}

export function QuadrantBox({
  quadrantKey,
  title,
  subtitle,
  tasks,
  accent,
  onComplete,
  onMoveTask,
  dissolvingIds,
}: QuadrantBoxProps) {
  const [dragOver, setDragOver] = useState(false);
  const visible = tasks.filter((t) => !t.is_completed || dissolvingIds.has(t.id));

  const handleDragOver = (e: DragEvent) => {
    if (e.dataTransfer.types.includes(DRAG_MIME)) {
      e.preventDefault();
      e.dataTransfer.dropEffect = "move";
      setDragOver(true);
    }
  };

  const handleDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    try {
      const { taskId, fromQuadrant } = JSON.parse(e.dataTransfer.getData(DRAG_MIME));
      if (fromQuadrant !== quadrantKey) {
        onMoveTask(taskId, fromQuadrant, quadrantKey);
      }
    } catch {
      /* ignore bad drag data */
    }
  };

  return (
    <div
      className={`quadrant-box ${dragOver ? "drag-over" : ""}`}
      style={{ borderTopColor: accent, borderTopWidth: 3 }}
      onDragOver={handleDragOver}
      onDragLeave={() => setDragOver(false)}
      onDrop={handleDrop}
    >
      <div className="quadrant-header">
        <h3 style={{ color: accent }}>{title}</h3>
        <span className="quadrant-sub">{subtitle}</span>
      </div>
      <div className="quadrant-tasks">
        {visible.length === 0 && (
          <p className="empty-quadrant">{dragOver ? "Drop here" : "All clear here — enjoy the calm ✨"}</p>
        )}
        {visible.map((task) => (
          <TaskCard
            key={task.id}
            task={task}
            fromQuadrant={quadrantKey}
            onComplete={onComplete}
            dissolving={dissolvingIds.has(task.id)}
          />
        ))}
      </div>
    </div>
  );
}

interface ProgressHorizonProps {
  percent: number;
}

export function ProgressHorizon({ percent }: ProgressHorizonProps) {
  return (
    <div className="progress-horizon">
      <div className="progress-track">
        <div className="progress-fill" style={{ width: `${percent}%` }} />
        <div className="progress-glow" style={{ left: `${percent}%` }} />
      </div>
      <span className="progress-label">
        {Math.round(percent)}% of today — you&apos;re doing great
      </span>
    </div>
  );
}

interface FixedScheduleProps {
  tasks: Task[];
}

export function FixedSchedule({ tasks }: FixedScheduleProps) {
  if (tasks.length === 0) return null;

  return (
    <div className="fixed-schedule">
      <h3>Today&apos;s schedule</h3>
      <div className="timeline">
        {tasks.map((task) => (
          <div key={task.id} className="timeline-item">
            <span className="timeline-time">
              {task.start_time ? new Date(task.start_time).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "—"}
            </span>
            <div className="timeline-dot" />
            <div className="timeline-content">
              <strong>{task.title}</strong>
              <span>{task.type.replace("_", " ")}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

interface CompletedHistoryProps {
  tasks: Task[];
}

export function CompletedHistory({ tasks }: CompletedHistoryProps) {
  const [open, setOpen] = useState(true);

  if (tasks.length === 0) {
    return (
      <div className="completed-history">
        <h3>Done lately</h3>
        <p className="empty-history">Nothing completed yet — you&apos;ve got this.</p>
      </div>
    );
  }

  return (
    <div className="completed-history">
      <button type="button" className="history-toggle" onClick={() => setOpen(!open)}>
        <h3>Done lately</h3>
        <span className="history-count">{tasks.length}</span>
        <span className="history-chevron">{open ? "▾" : "▸"}</span>
      </button>
      {open && (
        <ul className="history-list">
          {tasks.map((task) => (
            <li key={task.id} className="history-item">
              <span className="history-check">✓</span>
              <div>
                <span className="history-title">{task.title}</span>
                <span className="history-meta">
                  {task.type.replace("_", " ")}
                  {task.due_date && ` · ${new Date(task.due_date).toLocaleDateString()}`}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function useDissolve(onRemoved: (id: number, task?: Task) => void) {
  const [dissolvingIds, setDissolvingIds] = useState<Set<number>>(new Set());

  const dissolve = (id: number, task?: Task) => {
    setDissolvingIds((prev) => new Set(prev).add(id));
    setTimeout(() => {
      setDissolvingIds((prev) => {
        const next = new Set(prev);
        next.delete(id);
        return next;
      });
      onRemoved(id, task);
    }, 500);
  };

  return { dissolvingIds, dissolve };
}
