const assert=require('node:assert/strict')
const fs=require('node:fs')
const ts=require('typescript')
const moduleExports={}
new Function('exports',ts.transpile(fs.readFileSync('src/lib/duel.ts','utf8'),{
 module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022
}))(moduleExports)
const {decide,active}=moduleExports
const report={status:'shadow',blocked:['夜盤·多·強'],deadline:'2020-01-01',expires:'2099-01-01 00:00',
 validation:{old:{n:20,net:500,avg:25,dd:200},new:{n:20,net:600,avg:30,dd:100},
 weeks:12,lower:1,checks:Object.fromEntries(Array.from({length:10},(_,i)=>[i,true]))}}
const signal=()=>decide(report,'夜盤+美股盤中','多',9)
assert(signal().veto && !signal().apply)
report.status='active'
assert(signal().apply)
assert(!decide(report,'夜盤','多',7).apply)
assert(!decide(report,'日盤','多',9).apply)
assert(!decide(report,'夜盤','空',-9).apply)
assert(!active(null))
report.validation.checks[2]=false
assert(!signal().apply)
report.validation.checks[2]=true
report.validation.new.n=19
assert(!signal().apply)
report.validation.new.n=20
report.expires='2020-01-01 00:00'
assert(!signal().apply)
console.log('PASS: shadow, promotion, context, sample, expiry, rollback')
