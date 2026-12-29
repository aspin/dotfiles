import { expect, test } from 'claude-code/testing'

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

const PIN = { tool: 'mcp__pinned-note__pin', tool_use_id: 'pin' } as const
const START = { cwd: '/', surface: 'terminal', isInteractive: true } as const

test('pinning sets the note, opens the pane and points out changes', async ($, on) => {
  let opened = 0
  let toasts = 0
  const lasts: unknown[] = []
  on('command.register', () => ({ value: { command: 'pinned' } }))
  on('tool.register', () => ({ value: { tool: PIN.tool } }))
  on('ui.open', () => {
    opened++
    return { value: { isPlaced: true } }
  })
  on('ui.toast', () => {
    toasts++
    return { value: undefined }
  })
  on('state.set', (_, e, next) => {
    lasts.push(e.lasts)
    return next(e)
  })
  on('session.start', (_, e) => ({ cwd: e.cwd }))

  await $.session.start(START)
  expect(opened).toBe(0)
  const ui = await $.ui.mount(PANE)
  expect((await ui.find({ type: 'Text' }))?.text).toMatch(/Nothing is pinned/)

  await $.tool.run({ ...PIN, text: '1. One' })
  expect((await ui.find({ type: 'Markdown' }))?.text).toBe('1. One')
  expect(opened).toBe(1)
  expect(toasts).toBe(0)

  await $.tool.run({ ...PIN, text: '1. Two' })
  expect((await ui.find({ type: 'Markdown' }))?.text).toBe('1. Two')
  expect(toasts).toBe(1)
  expect(lasts).toEqual(['transcript', 'transcript'])

  expect(await $.tool.run({ ...PIN })).toMatchObject({ result: '1. Two' })
  await $.tool.run({ ...PIN, text: '' })
  expect((await ui.find({ type: 'Text' }))?.text).toMatch(/Nothing is pinned/)
  await ui.unmount()
})
