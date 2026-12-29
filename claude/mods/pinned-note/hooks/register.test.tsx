import { expect, mock, test } from 'claude-code/testing'

const PANE = {
  plugin: 'pinned-note',
  component: 'Pane',
  requestId: 'pinned-note',
  surface: 'terminal',
  props: {
    title: 'Pinned note',
    isFocused: false,
    bodyColumns: 50,
    placement: 'dock',
    scroll: { offset: 0, bodyRows: 40 },
    view: {},
  },
} as const

test('the pane follows the file and shows the note once', async ($, on) => {
  let file = '1. One\n2. Two'
  const toasts: string[] = []
  const clock = mock.clock(on)
  on('command.register', () => ({ value: { command: 'pinned' } }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('ui.toast', (_, e) => {
    toasts.push(JSON.stringify(e))
    return { value: undefined }
  })
  mock.env(on, { HOME: '/home/me' })
  on('fs.read', (_, e) => {
    expect(e.path).toBe('/home/me/.claude/pinned-note.md')
    return { value: file }
  })
  on('session.start', (_, e) => ({ cwd: e.cwd }))

  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount(PANE)
  expect((await ui.find({ type: 'Markdown' }))?.text).toBe('1. One\n2. Two')
  expect(toasts.length).toBe(0)

  file = '1. One\n2. Three'
  await clock.advance(1000)
  expect((await ui.find({ type: 'Markdown' }))?.text).toBe(file)
  expect(toasts.length).toBe(1)
  await ui.unmount()
})
