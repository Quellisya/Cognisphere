type CelestialRef={id:string;parent:string;archived?:boolean}

/** Archived parents and their satellites leave the active desk/scene, not storage.
 * Original references and the lifecycle manager still use the unfiltered roster. */
export function archivedBodyIds(bodies:readonly CelestialRef[]):Set<string>{
  const children=new Map<string,string[]>(),pending:string[]=[]
  for(const body of bodies){
    if(body.archived===true)pending.push(body.id)
    const siblings=children.get(body.parent)
    if(siblings)siblings.push(body.id)
    else children.set(body.parent,[body.id])
  }
  const ids=new Set<string>()
  while(pending.length){
    const id=pending.pop()!
    if(ids.has(id))continue
    ids.add(id)
    for(const child of children.get(id)??[])pending.push(child)
  }
  return ids
}

export function activeWorkbenchBodies<T extends CelestialRef>(bodies:T[],omitted?:ReadonlySet<string>):T[]
export function activeWorkbenchBodies<T extends CelestialRef>(bodies:readonly T[],omitted?:ReadonlySet<string>):readonly T[]
export function activeWorkbenchBodies<T extends CelestialRef>(bodies:readonly T[],omitted:ReadonlySet<string>=archivedBodyIds(bodies)):readonly T[]{
  return omitted.size?bodies.filter(body=>!omitted.has(body.id)):bodies
}
