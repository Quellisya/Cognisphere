import {expect,test} from 'vitest'
import {stableNoteHref,readStableNoteLink,noteReferences,clearNoteLocation} from './StableNoteLink'
test('stable note links carry opaque workspace and note identities and no filesystem path',()=>{
  const href=stableNoteHref('actual-workspace-uuid','actual-note-uuid')!
  expect(href).toBe('/?workspace=actual-workspace-uuid&note=actual-note-uuid')
  expect(readStableNoteLink(href.slice(1))).toEqual({present:true,link:{workspaceId:'actual-workspace-uuid',noteId:'actual-note-uuid'}})
  expect(stableNoteHref('C:\\Private\\folder','note-id')).toBeUndefined()
  expect(readStableNoteLink('?workspace=w&note=n&note=other')).toEqual({present:true})
  expect(readStableNoteLink('?workspace=w&note=../secret')).toEqual({present:true})
  expect(readStableNoteLink('?unrelated=setting')).toEqual({present:false})
  expect(clearNoteLocation('http://127.0.0.1:8131/?workspace=w&note=n&mode=x#top')).toBe('/?mode=x#top')
})
test('only explicit local/same-workspace note markdown references are followed',()=>{
  const markdown='[one](note:abc) [duplicate](note:abc) [two](/?workspace=w&note=def) [wrong work](/?workspace=other&note=private) [external](https://example.com/?workspace=w&note=no) [malformed](note:../secret)'
  expect(noteReferences(markdown,'w')).toEqual([{noteId:'abc',title:'one'},{noteId:'def',title:'two'}])
})
