import {useText} from './Display'
import {visualTypes,type C4VisualType} from './C4DomainClient'
import './c4-domain.css'

const types:Record<C4VisualType,{label:string;detail:string}>={
 'temperate-coast':{label:'温带滨海',detail:'连续海岸、森林山谷与港城'},
 'rocky-highland':{label:'岩谷高地',detail:'高差峡谷、岩台与山城'},
 'wetland-archipelago':{label:'湿地群岛',detail:'水网、群岛、桥路与水边聚落'},
 'arid-sandstone':{label:'干旱沙岩',detail:'风蚀沙岩、干谷与绿洲聚落'},
 'polar-ice':{label:'冰雪高纬',detail:'冰川、极地光线与避风聚落'},
 'volcanic-geothermal':{label:'火山地热',detail:'火山脊、熔岩地貌与地热聚落'}
}
export const planetTypeLabel=(type:C4VisualType,t:(text:string)=>string=s=>s)=>types[type]?t(types[type].label):type
export function C4PlanetPicker({value,onChange,disabled=false,compact=false}:{value:C4VisualType;onChange:(value:C4VisualType)=>void;disabled?:boolean;compact?:boolean}){
 const t=useText()
 return <fieldset className={'c4-planet-picker'+(compact?' c4-planet-picker-compact':'')} disabled={disabled} data-c4-planet-picker><legend>{t("行星环境类型")}</legend><p>{t("选择自然环境，不绑定知识分类、掌握度或奖励。下图为环境类型概念图。")}</p>
   <div>{visualTypes.map(type=><label key={type} data-c4-planet-type={type} data-selected={value===type}>
    <input type="radio" name="c4-visual-type" value={type} checked={value===type} onChange={()=>onChange(type)} aria-label={t(types[type].label)}/>
    <img src={'/planet-atlas/'+type+'.svg'} alt="" draggable={false}/><strong>{t(types[type].label)}</strong><small>{t(types[type].detail)}</small>
   </label>)}</div>
 </fieldset>
}
