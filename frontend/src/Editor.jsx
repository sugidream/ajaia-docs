import { EditorContent, useEditor } from '@tiptap/react'
import StarterKit from '@tiptap/starter-kit'

const LISTS = `
.tiptap ul { display: block !important; list-style: disc !important; padding-left: 28px !important; }
.tiptap ol { display: block !important; list-style: decimal !important; padding-left: 28px !important; }
.tiptap li { display: list-item !important; }
`

export default function Editor({ content, editable, onChange }) {
  const editor = useEditor({
    extensions: [StarterKit],
    content,
    editable,
    onUpdate: ({ editor }) => onChange(editor.getHTML()),
  })

  if (!editor) return null
  const run = () => editor.chain().focus()
  const button = (label, action) => (
    <button onMouseDown={(e) => e.preventDefault()} onClick={action}>{label}</button>
  )

  return (
    <div>
      <style>{LISTS}</style>
      {editable && (
        <>
          {button('Undo', () => run().undo().run())}
          {button('Redo', () => run().redo().run())}
          {button('Bold', () => run().toggleBold().run())}
          {button('Italic', () => run().toggleItalic().run())}
          {button('Underline', () => run().toggleUnderline().run())}
          {button('H1', () => run().toggleHeading({ level: 1 }).run())}
          {button('H2', () => run().toggleHeading({ level: 2 }).run())}
          {button('Bullet list', () => run().toggleBulletList().run())}
          {button('Number list', () => run().toggleOrderedList().run())}
        </>
      )}
      <div style={{ border: '1px solid gray', padding: 10, margin: '8px 0' }}>
        <EditorContent editor={editor} />
      </div>
    </div>
  )
}
