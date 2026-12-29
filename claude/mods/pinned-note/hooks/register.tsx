import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Note } from '../types'

const PANE = 'pinned-note'
const TITLE = 'Pinned note'
const FILE = '.claude/pinned-note.md' // under the home folder

const note = atom(
  { plugin: 'pinned-note', key: 'note' } as const,
  { text: '' } as Note,
  { shape: 'note-2' },
)

async function refresh($: EngineInterface) {
  // An unreadable file keeps the last note on screen.
  const home = await $.env.get('HOME')
  const text = await $.fs.read(`${home}/${FILE}`).catch(() => undefined)
  if (text === undefined) return
  const before = (await read($, note)).text
  if (text === before) return
  await update($, note, () => ({ text }))
  if (before !== '') await $.ui.toast('The pinned note changed')
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'pinned', description: 'Show the pinned note beside the chat' })
    await refresh($)
    void $.ui.open({ id: PANE, title: TITLE })
    $.clock.every(1000, () => refresh($))

    return next(e)
  })

  on('command.run', { command: 'pinned' }, async $ => {
    await refresh($)
    await $.ui.open({ id: PANE, title: TITLE })

    return { text: 'Pinned note opened.' }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Markdown, Text } = $.ui.resolve(e)
    const { text } = await read($, note)
    if (!text) return <Text dimColor>Nothing is pinned.</Text>

    return <Markdown text={text} />
  })
}
