import { useEffect, useState } from 'react'
import Editor from './Editor.jsx'

const USERS = ['alice', 'bob', 'carol']
const STATUS = { pending: 'Waiting for review', approved: 'Approved', changes: 'Needs changes' }

export default function App() {
  const [user, setUser] = useState(() => sessionStorage.getItem('user') || 'alice')
  const [docs, setDocs] = useState([])
  const [doc, setDoc] = useState(null)
  const [opened, setOpened] = useState(0)
  const [dirty, setDirty] = useState(false)
  const [message, setMessage] = useState('')
  const [search, setSearch] = useState('')
  const [target, setTarget] = useState('')
  const [role, setRole] = useState('edit')
  const [note, setNote] = useState('')
  const [comment, setComment] = useState('')

  async function request(url, method = 'GET', body) {
    const isFile = body instanceof FormData
    const res = await fetch(url, {
      method,
      headers: isFile ? { 'X-User': user } : { 'X-User': user, 'Content-Type': 'application/json' },
      body: isFile ? body : body && JSON.stringify(body),
    })
    const data = await res.json()
    if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Please check your input')
    return data
  }

  const load = () => request('/api/documents').then(setDocs).catch((e) => setMessage(e.message))

  useEffect(() => { load() }, [user])

  async function attempt(action) {
    try {
      await action()
      load()
    } catch (e) {
      setMessage(e.message)
    }
  }

  useEffect(() => {
    if (!dirty) return
    const warn = (e) => { e.preventDefault(); e.returnValue = '' }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])

  const canLeave = () => !dirty || window.confirm('You have unsaved changes. Discard them?')

  function show(d) {
    setDoc(d)
    setOpened((n) => n + 1)
    setDirty(false)
    setMessage('')
    setTarget('')
    setNote('')
    setComment('')
  }

  function changeUser(name) {
    if (!canLeave()) return
    sessionStorage.setItem('user', name)
    setUser(name)
    setDocs([])
    show(null)
  }

  const open = (id) => canLeave() && attempt(async () => show(await request(`/api/documents/${id}`)))
  const create = () => canLeave() && attempt(async () => show(await request('/api/documents', 'POST', {})))

  const save = () => attempt(async () => {
    const saved = await request(`/api/documents/${doc.id}`, 'PUT', doc)
    setDoc(saved)
    setDirty(false)
    setMessage('Saved')
  })

  const share = () => attempt(async () => {
    const { shares } = await request(`/api/documents/${doc.id}/share`, 'POST', { username: target, role })
    setDoc((current) => ({ ...current, shares }))
    setMessage(`Shared with ${target}`)
  })

  const unshare = (name) => attempt(async () => {
    const d = await request(`/api/documents/${doc.id}/share/${name}`, 'DELETE')
    // keep any unsaved title or content; only take the sharing and review fields
    const { shares, reviewer, review_note, review_status } = d
    setDoc((current) => ({ ...current, shares, reviewer, review_note, review_status }))
    setMessage(`Removed ${name}`)
  })

  const askReview = () => attempt(async () => {
    setDoc(await request(`/api/documents/${doc.id}/review-request`, 'POST', { reviewer: target, note }))
    setMessage('Review requested')
  })

  const review = (status) => attempt(async () => {
    setDoc(await request(`/api/documents/${doc.id}/review`, 'POST', { status, version: doc.version }))
    setMessage('Review sent')
  })

  const addComment = () => attempt(async () => {
    const { comments } = await request(`/api/documents/${doc.id}/comments`, 'POST', { text: comment })
    setDoc((current) => ({ ...current, comments }))
    setComment('')
  })

  function importFile(e) {
    const file = e.target.files[0]
    e.target.value = ''
    if (!file || !canLeave()) return
    const form = new FormData()
    form.append('file', file)
    attempt(async () => {
      show(await request('/api/documents/import', 'POST', form))
      setMessage('Imported')
    })
  }

  function edit(changes) {
    setDoc((current) => ({ ...current, ...changes }))
    setDirty(true)
    setMessage('Not saved')
  }

  const words = (doc?.content || '')
    .replace(/<\/(p|h\d|li)>|<br\s*\/?>/g, ' ')
    .replace(/<[^>]*>/g, '')
    .split(/\s+/)
    .filter(Boolean).length

  const list = (title, items) => (
    <section>
      <h3>{title}</h3>
      <ul>
        {items
          .filter((d) => d.title.toLowerCase().includes(search.toLowerCase()))
          .map((d) => (
            <li key={d.id}>
              <button onClick={() => open(d.id)}>
                {d.title}{d.review_status && ` (${STATUS[d.review_status]})`}
              </button>
            </li>
          ))}
      </ul>
    </section>
  )

  return (
    <main style={{ maxWidth: 700, margin: '30px auto', fontFamily: 'sans-serif' }}>
      <h1>My Documents</h1>
      <p>
        Logged in as:{' '}
        <select value={user} onChange={(e) => changeUser(e.target.value)}>
          {USERS.map((u) => <option key={u}>{u}</option>)}
        </select>
      </p>
      <button onClick={create}>+ New document</button>
      <p>
        Import (.txt, .md, .docx): <input type="file" accept=".txt,.md,.docx" onChange={importFile} />
      </p>
      <input placeholder="Search by title" value={search} onChange={(e) => setSearch(e.target.value)} />
      {list('My documents', docs.filter((d) => d.owner === user))}
      {list('Shared with me', docs.filter((d) => d.owner !== user))}
      {doc && (
        <div>
          {doc.review_status && (
            <p>
              <b>Review by {doc.reviewer}: {STATUS[doc.review_status]}</b>
              {doc.review_note && <><br />Note: {doc.review_note}</>}
            </p>
          )}
          {doc.reviewer === user && doc.review_status && (
            <p>
              <button onClick={() => review('approved')} disabled={dirty}>Approve</button>
              <button onClick={() => review('changes')} disabled={dirty}>Needs changes</button>
            </p>
          )}
          {doc.role === 'view' && <p><i>View only</i></p>}
          <input value={doc.title} readOnly={doc.role === 'view'} onChange={(e) => edit({ title: e.target.value })} style={{ width: '100%' }} />
          <Editor key={opened} content={doc.content} editable={doc.role !== 'view'} onChange={(content) => edit({ content })} />
          <p>{words} words, about {Math.ceil(words / 200)} min read</p>
          {doc.role !== 'view' && <button onClick={save}>Save</button>}
          <p>{message}</p>
          <h3>Comments</h3>
          {doc.comments?.map((c) => <p key={c.id}><b>{c.author}:</b> {c.text}</p>)}
          <p>
            <input placeholder="Add a comment" maxLength={500} value={comment} onChange={(e) => setComment(e.target.value)} />{' '}
            <button onClick={addComment} disabled={!comment.trim()}>Comment</button>
          </p>
          {doc.role === 'owner' && (
            <div>
              Share with:{' '}
              <select value={target} onChange={(e) => setTarget(e.target.value)}>
                <option value="">Choose user</option>
                {USERS.filter((u) => u !== user).map((u) => <option key={u}>{u}</option>)}
              </select>{' '}
              <select value={role} onChange={(e) => setRole(e.target.value)}>
                <option value="edit">Can edit</option>
                <option value="view">Can view</option>
              </select>{' '}
              <button onClick={share} disabled={!target}>Share</button>
              {doc.shares?.map((s) => (
                <p key={s.username}>
                  {s.username} ({s.role === 'view' ? 'can view' : 'can edit'}){' '}
                  <button onClick={() => unshare(s.username)}>Remove</button>
                </p>
              ))}
              <p>
                <input placeholder="Note for reviewer" maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} />{' '}
                <button onClick={askReview} disabled={!target || dirty}>Request review</button>
              </p>
            </div>
          )}
        </div>
      )}
      {!doc && <p>{message}</p>}
    </main>
  )
}