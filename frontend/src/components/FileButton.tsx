import { FileUp } from "lucide-react";
import { useRef } from "react";
import { ACCEPTED_FILES, FILE_HINT } from "../api";

export function FileButton(props: {
  label: string;
  busy: boolean;
  className?: string;
  onFile: (file: File) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <>
      <button
        type="button"
        className={props.className ?? "button"}
        title={FILE_HINT}
        disabled={props.busy}
        onClick={() => input.current?.click()}
      >
        <FileUp size={17} aria-hidden /> {props.busy ? "Reading file…" : props.label}
      </button>
      <input
        ref={input}
        type="file"
        hidden
        accept={ACCEPTED_FILES}
        aria-label={props.label}
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = ""; // so the same file can be chosen again
          if (file) props.onFile(file);
        }}
      />
    </>
  );
}
