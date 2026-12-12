import { EditorContent, useEditor } from '@tiptap/react'
import StarterKit from '@tiptap/starter-kit'

export default function Editor({ content, editable, onChange }) {
  const editor = useEditor({
    extensions: [StarterKit],
    content,
    editable,
    onUpdate: ({ editor }) => onChange(editor.getHTML()),
  })

  if (!editor) return null
  const run = () => editor.chain().focus()

  return (
    <div>
      {editable && (
        <>
          <button onClick={() => run().undo().run()}>Undo</button>
          <button onClick={() => run().redo().run()}>Redo</button>
          <button onClick={() => run().toggleBold().run()}>Bold</button>
          <button onClick={() => run().toggleItalic().run()}>Italic</button>
          <button onClick={() => run().toggleUnderline().run()}>Underline</button>
          <button onClick={() => run().toggleHeading({ level: 1 }).run()}>H1</button>
          <button onClick={() => run().toggleHeading({ level: 2 }).run()}>H2</button>
          <button onClick={() => run().toggleBulletList().run()}>Bullet list</button>
          <button onClick={() => run().toggleOrderedList().run()}>Number list</button>
        </>
      )}
      <div style={{ border: '1px solid gray', padding: 10, margin: '8px 0' }}>
        <EditorContent editor={editor} />
      </div>
    </div>
  )
}