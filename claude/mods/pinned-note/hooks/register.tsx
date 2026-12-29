import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Note } from '../types'

const PANE = 'pinned-note'
const TITLE = 'Pinned note'

const note = atom(
  { plugin: 'pinned-note', key: 'note' } as const,
  { text: '' } as Note,
  { shape: 'note-2' },
)

const open = ($: EngineInterface) => $.ui.open({ id: PANE, title: TITLE })

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'pinned', description: "Show this session's pinned note beside the chat" })
    await $.tool.register({
      name: 'pin',
      title: 'Pin note',
      description:
        "Sets this session's pinned note, which the user sees in a pane beside the chat. " +
        'Use it when the user asks to pin something, and to keep a pinned note current as the work moves on. ' +
        '`text` is Markdown and replaces the whole note; an empty string clears it. ' +
        'Leave `text` out to read the note without changing it.',
      inputSchema: {
        type: 'object',
        properties: { text: { type: 'string', description: 'The whole note, in Markdown' } },
      },
      isDeferred: false,
    })
    // A resumed session brings its note back.
    if ((await read($, note)).text) void open($)

    return next(e)
  })

  on('tool.run', { tool: 'mcp__pinned-note__pin' }, async ($, e) => {
    const { text } = e
    const before = (await read($, note)).text
    if (text === undefined) return { result: before || 'Nothing is pinned.' }
    if (text === before) return { result: 'The note already says that.' }

    // Kept with the conversation: a resume or a fork has it, /clear starts without it.
    await update($, note, () => ({ text }), { lasts: 'transcript' })
    if (!text) return { result: 'Note cleared.' }
    if (before) await $.ui.toast('The pinned note changed')
    const { isPlaced } = await open($)

    return { result: isPlaced ? 'Pinned.' : 'Pinned, but the pane is not showing. The user can open it with /pinned.' }
  })

  on('command.run', { command: 'pinned' }, async $ => {
    await open($)

    return { text: 'Pinned note opened.' }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Markdown, Text } = $.ui.resolve(e)
    const { text } = await read($, note)
    if (!text) return <Text dimColor>Nothing is pinned in this session. Ask Claude to pin something.</Text>

    return <Markdown text={text} />
  })
}
