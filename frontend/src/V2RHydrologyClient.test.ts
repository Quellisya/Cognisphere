import {afterEach,expect,test,vi} from 'vitest'
import {checkedProtection,readHydrologyProtection,sameProtection} from './V2RHydrologyClient'
const scope={path:'synthetic',planetId:'planet',workspaceId:'workspace'}
const revision='a'.repeat(64)
const response=(footprints:unknown)=>({workspaceId:'workspace',planetId:'planet',revision,footprints})
afterEach(()=>vi.unstubAllGlobals())

test('anonymous protection is exact, canonical, immutable and never drops malformed coordinates',()=>{
 const raw=response([{x:120,z:340,ignored:'private note never retained'},{x:-2,z:3},{x:120,z:340}])
 const value=checkedProtection(raw,scope)
 expect(value.footprints).toEqual([{x:-2,z:3},{x:120,z:340}]);expect(Object.isFrozen(value.footprints)).toBe(true)
 expect(sameProtection(value,checkedProtection(response([{x:120,z:340},{x:-2,z:3}]),scope))).toBe(true)
 expect(sameProtection(value,checkedProtection(response([{x:121,z:340}]),scope))).toBe(false)
 for(const bad of [{...raw,workspaceId:'foreign'},{...raw,planetId:'foreign'},{...raw,revision:'no digest'},response([{x:NaN,z:0}]),response([{x:1e10,z:0}]),response([{x:1,z:'2'}])])expect(()=>checkedProtection(bad,scope)).toThrow()
})

test('read-only authenticated same-origin POST keeps scope in body and token in header',async()=>{
 const fetcher=vi.fn().mockResolvedValue(new Response(JSON.stringify(response([{x:42,z:80}])),{status:200}))
 vi.stubGlobal('fetch',fetcher)
 const controller=new AbortController()
 expect(await readHydrologyProtection(scope,'test-token',controller.signal)).toEqual(response([{x:42,z:80}]))
 expect(fetcher).toHaveBeenCalledWith('/api/v2/surface/hydrology-protection',{
  method:'POST',signal:controller.signal,cache:'no-store',headers:{'Content-Type':'application/json','X-Session':'test-token'},body:JSON.stringify({path:'synthetic',planetId:'planet'})})
 fetcher.mockResolvedValue(new Response('{}',{status:403}))
 await expect(readHydrologyProtection(scope,'revoked',controller.signal)).rejects.toThrow()
})
