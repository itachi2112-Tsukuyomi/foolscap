import { useEditorState, type Editor } from "@tiptap/react";
import {
  Bold,
  Italic,
  List,
  ListOrdered,
  Quote,
  Redo2,
  Strikethrough,
  Underline,
  Undo2,
  type LucideIcon,
} from "lucide-react";
import type { ReactNode } from "react";

const HEADINGS = [1, 2, 3] as const;

export function Toolbar({ editor, children }: { editor: Editor; children?: ReactNode }) {
  const state = useEditorState({
    editor,
    selector: ({ editor }) => ({
      block: String(HEADINGS.find((level) => editor.isActive("heading", { level })) ?? "text"),
      bold: editor.isActive("bold"),
      italic: editor.isActive("italic"),
      underline: editor.isActive("underline"),
      strike: editor.isActive("strike"),
      bulletList: editor.isActive("bulletList"),
      orderedList: editor.isActive("orderedList"),
      blockquote: editor.isActive("blockquote"),
      canUndo: editor.can().undo(),
      canRedo: editor.can().redo(),
    }),
  });

  function setBlock(value: string) {
    const chain = editor.chain().focus();
    const level = HEADINGS.find((heading) => String(heading) === value);
    (level ? chain.setHeading({ level }) : chain.setParagraph()).run();
  }

  const tool = (label: string, Icon: LucideIcon, run: () => void, active?: boolean, off = false) => (
    <button
      type="button"
      className="tool"
      aria-label={label}
      title={label}
      aria-pressed={active}
      disabled={off}
      onMouseDown={(event) => event.preventDefault()} // keep the text selection
      onClick={run}
    >
      <Icon size={18} aria-hidden />
    </button>
  );

  return (
    <div className="toolbar" role="toolbar" aria-label="Formatting">
      <select
        aria-label="Text style"
        value={state.block}
        onChange={(event) => setBlock(event.target.value)}
      >
        <option value="text">Normal text</option>
        <option value="1">Heading 1</option>
        <option value="2">Heading 2</option>
        <option value="3">Heading 3</option>
      </select>
      <span className="tool-group">
        {tool("Bold", Bold, () => editor.chain().focus().toggleBold().run(), state.bold)}
        {tool("Italic", Italic, () => editor.chain().focus().toggleItalic().run(), state.italic)}
        {tool(
          "Underline",
          Underline,
          () => editor.chain().focus().toggleUnderline().run(),
          state.underline,
        )}
        {tool(
          "Strikethrough",
          Strikethrough,
          () => editor.chain().focus().toggleStrike().run(),
          state.strike,
        )}
      </span>
      <span className="tool-group">
        {tool(
          "Bulleted list",
          List,
          () => editor.chain().focus().toggleBulletList().run(),
          state.bulletList,
        )}
        {tool(
          "Numbered list",
          ListOrdered,
          () => editor.chain().focus().toggleOrderedList().run(),
          state.orderedList,
        )}
        {tool(
          "Quote",
          Quote,
          () => editor.chain().focus().toggleBlockquote().run(),
          state.blockquote,
        )}
      </span>
      <span className="tool-group">
        {tool(
          "Undo",
          Undo2,
          () => editor.chain().focus().undo().run(),
          undefined,
          !state.canUndo,
        )}
        {tool(
          "Redo",
          Redo2,
          () => editor.chain().focus().redo().run(),
          undefined,
          !state.canRedo,
        )}
      </span>
      {children}
    </div>
  );
}
