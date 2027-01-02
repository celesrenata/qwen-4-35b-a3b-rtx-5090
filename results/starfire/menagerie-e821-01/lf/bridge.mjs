import {resolve} from 'node:path'
import {createInterface} from 'node:readline'
import {createRequire} from 'node:module'
import fs from 'node:fs'
const req=createRequire(resolve('src/package.json'))
async function src(p){const m=await import(resolve('src/core/'+p+'.ts'));return m.default??m}
const {buildParallelWorkerMessage}=await src('task/parallelWorkerPrompt')
const {normalizeWorkerResult}=await src('task/normalizeWorkerResult')
const gate=await src('task/verificationGate')
const {workerResultSchema}=req('@roo-code/types')
const es=req('esbuild')
const raw=fs.readFileSync('src/core/tools/ParallelTasksTool.ts','utf8')
const code=raw.slice(raw.indexOf('export const MAX_WORKER_PARENT_RESULT_CHARS'),raw.indexOf('/**\n * Physical-placement keys'))
const mod={}
new Function('exports','module','workerResultSchema',es.transformSync(code,{loader:'ts',format:'cjs'}).code)(mod,mod,workerResultSchema)
const parser=req(process.argv[2]).NativeToolCallParser
const tools=[]
for(const name of ['read_file','write_to_file','execute_command','attempt_completion']){
 const m=await src('prompts/tools/native-tools/'+name)
 tools.push(m[name]??m.default??m)
}
function act(x){
 if(x.op==='strict')return workerResultSchema.safeParse(JSON.parse(x.raw)).success
 if(x.op==='init')return {tools,contract:buildParallelWorkerMessage({message:'PACKET',mode:'code'},'E821','/work')}
 if(x.op==='parse')return parser.parseToolCall(x.call)?.nativeArgs??null
 const result=normalizeWorkerResult(x.raw,{workerName:'e821'})
 const parent=mod.exports.compactParallelTasksResultForParent({batchId:'e821',tasks:[{mode:'code',name:'worker',state:'completed',result:JSON.stringify(result)}]}).tasks[0]
 const criteria=Object.keys(x.checks)
 const verifierResult=gate.buildVerifierResult(criteria,criteria.map(criterion=>({criterion,passed:x.checks[criterion]})))
 const audit=gate.gateParentOutcome({policy:{required:true,criteria},implementerState:'completed',verifierState:'completed',verifierResult})
 return {result,parent,verifierResult,audit}
}
for await(const l of createInterface({input:process.stdin})){try{console.log(JSON.stringify(act(JSON.parse(l))))}catch(e){console.log(JSON.stringify({exception:String(e)}))}}
