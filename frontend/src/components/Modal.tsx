import { X } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";

/** The browser's own <dialog>, which handles focus, Escape and the backdrop. */
export function Modal(props: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      className="modal"
      aria-labelledby="modal-title"
      onCancel={(event) => {
        event.preventDefault();
        props.onClose();
      }}
      onClick={(event) => event.target === ref.current && props.onClose()}
    >
      <div className="modal-body">
        <header>
          <h2 id="modal-title">{props.title}</h2>
          <button className="icon-button" aria-label="Close" onClick={props.onClose}>
            <X size={18} />
          </button>
        </header>
        {props.children}
      </div>
    </dialog>
  );
}
