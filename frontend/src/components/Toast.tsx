import { X } from "lucide-react";

export interface ToastItem {
  id: number;
  message: string;
  variant: "success" | "error";
}

interface ToastProps {
  toasts: ToastItem[];
  onDismiss: (id: number) => void;
}

export function ToastContainer({ toasts, onDismiss }: ToastProps) {
  if (toasts.length === 0) return null;

  return (
    <div className="toast-container" aria-live="polite">
      {toasts.map((toast) => (
        <div key={toast.id} className={`toast ${toast.variant}`}>
          <span>{toast.message}</span>
          <button
            type="button"
            className="btn btn-ghost"
            style={{ padding: 4 }}
            onClick={() => onDismiss(toast.id)}
            aria-label="Cerrar notificación"
          >
            <X size={14} />
          </button>
        </div>
      ))}
    </div>
  );
}
