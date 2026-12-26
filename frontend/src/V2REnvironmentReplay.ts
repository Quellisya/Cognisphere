import type {SceneBody} from './V2RSceneModel'
import {visualTypes,type C4Recipe} from './C4DomainClient'

export type EnvironmentReplayKind='preview'|'history'
export type EnvironmentReplay={
 planet:SceneBody;
 environmentKey:string;
 kind:EnvironmentReplayKind;
 receiptId:string;
 /** This is environment-only, never a saved universe or prior knowledge snapshot. */
 readOnly:true;
}
const valid=(value:unknown):value is C4Recipe=>{
 if(!value||typeof value!=='object')return false
 const recipe=value as Partial<C4Recipe>
 return recipe.version===1&&typeof recipe.visualType==='string'&&visualTypes.includes(recipe.visualType)&&
  Number.isInteger(recipe.seed)&&recipe.seed!>=0&&recipe.seed!<=0xffffffff
}
/** A historic null recipe explicitly means A8 legacy. Undefined/invalid
 * input is a failed lookup, not permission to replace an existing environment. */
export function replayEnvironment(
 planet:SceneBody,planetId:string,recipe:unknown,receiptId:string,kind:EnvironmentReplayKind
):EnvironmentReplay|undefined{
 if(planet.id!==planetId||planet.archived||!receiptId||(recipe!==null&&!valid(recipe)))return undefined
 const copy={...planet}
 if(recipe===null){
  delete copy.environmentRecipe;delete copy.visualType
 }else{
  const v=recipe as C4Recipe
  copy.environmentRecipe={version:1,visualType:v.visualType,seed:v.seed}
  copy.visualType=v.visualType
 }
 return {planet:copy,readOnly:true,kind,receiptId,
  environmentKey:recipe===null?planet.id+':legacy-A8':planet.id+':'+(recipe as C4Recipe).version+':'+(recipe as C4Recipe).visualType+':'+(recipe as C4Recipe).seed}
}
