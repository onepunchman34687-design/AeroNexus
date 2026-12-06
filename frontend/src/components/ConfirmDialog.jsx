import { useEffect, useId, useRef } from "react";
import Button from "./Button";

const CONFIRM_VARIANTS = {
  primary: "primary",
  danger: "danger",
  warning: "warning",
};

const FOCUSABLE =
  'button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), a[href]';

export default function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = "Confirm",
  tone = "primary",
  busy = false,
  confirmDisabled = false,
  children,
  onConfirm,
  onCancel,
}) {
  const panelRef = useRef(null);
  const restoreRef = useRef(null);
  // Keep the latest cancel handler so the effect below only depends on `open`.
  const cancelRef = useRef(onCancel);
  const titleId = useId();
  const descriptionId = useId();

  useEffect(() => {
    cancelRef.current = onCancel;
  }, [onCancel]);

  useEffect(() => {
    if (!open) return undefined;

    restoreRef.current = document.activeElement;
    const panel = panelRef.current;
    panel?.focus();

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    function onKeyDown(event) {
      if (event.key === "Escape") {
        event.preventDefault();
        cancelRef.current?.();
        return;
      }
      if (event.key !== "Tab" || !panel) return;

      const items = Array.from(panel.querySelectorAll(FOCUSABLE));
      if (items.length === 0) return;

      const first = items[0];
      const last = items[items.length - 1];

      if (event.shiftKey && (document.activeElement === first || document.activeElement === panel)) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = previousOverflow;
      restoreRef.current?.focus?.();
    };
  }, [open]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
      onClick={() => {
        if (!busy) cancelRef.current?.();
      }}
    >
      <div
        ref={panelRef}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={description ? descriptionId : undefined}
        onClick={(event) => event.stopPropagation()}
        className="w-full max-w-md rounded-lg border border-navy-soft bg-navy p-5 shadow-xl focus:outline-none"
      >
        <h2 id={titleId} className="text-lg font-semibold text-white">
          {title}
        </h2>
        {description && (
          <p id={descriptionId} className="mt-2 text-sm leading-relaxed text-slate-400">
            {description}
          </p>
        )}
        {children}
        <div className="mt-5 flex justify-end gap-3">
          <Button
            variant="ghost"
            onClick={() => cancelRef.current?.()}
            disabled={busy}
          >
            Cancel
          </Button>
          <Button
            variant={CONFIRM_VARIANTS[tone] ?? "primary"}
            onClick={onConfirm}
            busy={busy}
            disabled={confirmDisabled}
          >
            {busy ? "Working…" : confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}
