// Offline regression probes. Compare free-running calls under one fixed schema.
import {readFileSync, writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {Model, concat} from '../upstream/TACT/docs/engine/tact.js'
import {Tokenizer} from '../upstream/TACT/docs/engine/tokenizer.js'
import {requestText} from '../upstream/TACT/docs/engine/text.js'
const load=path=>readFileSync('upstream/TACT/docs/model/'+path)
const data=path=>JSON.parse(readFileSync('evidence/tuning/'+path+'.json'))
const train=data('metrics'), delta=data('gain-delta').delta
const weights=load('tact.safetensors')
assert.equal(createHash('sha256').update(weights).digest('hex'),train.originalWeightsSHA256)
const model=new Model(Uint8Array.from(weights).buffer,JSON.parse(load('config.json')))
const tokenizer=new Tokenizer(JSON.parse(load('tokenizer.json')))
const base=model.dec.final.slice()
const adapted=base.map((v,i)=>Math.f16round(v+delta[i]))
const tools=model.encode(train.toolIds)
const sensorText=train.request.slice(train.request.indexOf('\n'))
const rows=[]
const tests=[
  ['Turn left.','turnLeft',false],['Move up one block.','up',false],
  ['Dig the block below.','digDown',false],['Select slot 3.','select',false],
  ['Turn left.','turnLeft',true],['Turn right.','turnRight',true]
]
for (const [instruction,name,sensors] of tests) {
  const request=instruction+(sensors?sensorText:'')
  assert.notEqual(request,train.request)
  const expect=JSON.stringify([{name,arguments:name==='select'?{slot:3}:{}}])
  const ids=tokenizer.encode(requestText(request)).slice(0,256)
  const memory=concat(model.encode(ids),tools)
  const row={request,expect,sensors,ids}
  for (const [variant,params] of [['base',base],['adapted',adapted]]) {
    model.dec.final=params
    const output=model.generate(memory,32)
    const text=tokenizer.decode(output)
    row[variant]={text,output,exact:text===expect,hitCap:output.length===32}
  }
  console.log(instruction,sensors,row.base.text.slice(0,60),'=>',row.adapted.text.slice(0,60))
  rows.push(row)
}
model.dec.final=base
const summary={scope:'Same tool descriptions, six new instructions. Last two reuse the initial sensor text. No new world, no turtle execution.',cap:32,
  base:rows.filter(r=>r.base.exact).length,adapted:rows.filter(r=>r.adapted.exact).length,total:rows.length}
writeFileSync('evidence/tuning/probes.json',JSON.stringify({summary,rows},null,2)+'\n')
console.log(summary)
