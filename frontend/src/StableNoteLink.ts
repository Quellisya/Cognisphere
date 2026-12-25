/** A stable note reference is scoped to the opaque persisted workspace identity.
 * It never contains a host path, title, or copied note content. */
export type StableNoteLink={workspaceId:string;noteId:string}
const idPattern=/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/
export function validNoteId(value:string|undefined):value is string {
  return typeof value==='string'&&idPattern.test(value)
}
export function stableNoteHref(workspaceId:string|undefined,noteId:string|undefined):string|undefined {
  if(!validNoteId(workspaceId)||!validNoteId(noteId))return
  const query=new URLSearchParams({workspace:workspaceId,note:noteId})
  return '/?'+query.toString()
}
export function readStableNoteLink(search:string):{present:boolean,link?:StableNoteLink} {
  const query=new URLSearchParams(search)
  if(!query.has('note')&&!query.has('workspace'))return {present:false}
  const notes=query.getAll('note'),workspaces=query.getAll('workspace')
  if(notes.length!==1||workspaces.length!==1||!validNoteId(notes[0])||!validNoteId(workspaces[0]))return {present:true}
  return {present:true,link:{workspaceId:workspaces[0],noteId:notes[0]}}
}
export type NoteReference={noteId:string,title:string}
/** Recognize only deliberately authored same-workspace note link markup.
 * Ordinary URLs or lookalike names are not executable navigation. */
export function noteReferences(markdown:string,workspaceId?:string):NoteReference[] {
  const unique=new Map<string,NoteReference>()
  for(const match of markdown.matchAll(/\[([^\]\r\n]{1,160})\]\(([^)\r\n]{1,600})\)/g)){
    const target=match[2]
    let noteId:string|undefined
    if(target.startsWith('note:')){
      const local=target.slice(5)
      if(validNoteId(local))noteId=local
    }else if(target.startsWith('/?')||target.startsWith('?')){
      const result=readStableNoteLink(target.slice(target.indexOf('?')))
      if(result.link&&workspaceId&&result.link.workspaceId===workspaceId)noteId=result.link.noteId
    }
    if(noteId&&!unique.has(noteId))unique.set(noteId,{noteId,title:match[1]})
  }
  return [...unique.values()]
}
export function clearNoteLocation(current:string):string {
  const url=new URL(current,'http://127.0.0.1')
  url.searchParams.delete('note');url.searchParams.delete('workspace')
  return url.pathname+url.search+url.hash
}
