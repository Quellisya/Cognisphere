/** Route explicit AI expansion requests to an unexecuted preview surface.
 * Questions, negations, and generic knowledge analysis stay ordinary dialogue. */
export function g3KnowledgeMapIntent(message:string):'generate'|'continue'|'open'|'none'{
 const s=message.normalize('NFKC').trim().replace(/\s+/g,'')
 if(!s||s.startsWith('@')||/^(?:请问|请解释|解释|什么是|为什么|为何|如何|怎么|介绍|讲解|能否解释)/.test(s)||/(?:不要|不用|暂不|先别|不需要)(?:自动|帮我)?(?:生成|建|创建|拓展|扩展|打开)/.test(s))return 'none'
 const noun=/(?:全局知识(?:网络)?图|AI知识(?:拓展|扩展)图|知识(?:拓展|扩展)(?:图|网络)|完整知识网络图?|知识盲区图|未知知识(?:点|网络|图)|不知道自己不知道的知识|不知道你不知道的知识)/i
 if(/(?:请勿|不要|别|暂不|不用|先不|不需要).{0,80}(?:拓展|扩展|探索)|[？?]$/.test(s))return 'none'
 if(/^(?:请|帮我|请帮我)?从.{1,100}(?:向|到|往)未知知识(?:点)?(?:拓展|扩展|探索)[。！!]*$/.test(s)||/^(?:请|帮我|请帮我)?(?:拓展|扩展).{1,100}知识(?:面|点)?[。！!]*$/.test(s))return 'generate'
 if(!noun.test(s))return 'none'
 if(/(?:继续|接着|再次|再一轮|进一步|向外拓展|向外扩展)/.test(s))return 'continue'
 if(/(?:生成|创建|建立|构建|搭建|绘制|拓展|扩展|梳理|探索|发现|补齐|补全|帮我找|给我)/.test(s))return 'generate'
 if(/(?:打开|查看|进入|看看|浏览)/.test(s))return 'open'
 return 'none'
}
