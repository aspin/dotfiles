export type Note = {
  text: string
}

declare module 'claude-code' {
  interface PluginState {
    'pinned-note': { note: Shaped<Note> }
  }
}
